"""Where to put a panel's balloons so they leave faces clear (pure geometry;
all boxes in % of the page unless noted)."""
import math
from typing import Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

GRID_X, GRID_Y = 11, 17
SAMPLES = 5             # a face is checked at SAMPLES x SAMPLES points
BEAM = 40               # partial placements kept per balloon
NEAR_BEAM = 80          # the same when balloons are placed by their speakers
GAP = 0.5
TAIL = 0.144            # bubbles.draw_bubble: 0.12 * 1.2 of the shorter side
EDGE = 1.06             # the balloon's outline keeps this much clear of a face


# cost of a balloon's place relative to its speaker, where hiding a whole main face costs 100
NEAR = 0.06             # per px (of a 600 px wide page) between the balloon and the speaker's face
NEARER = 12.0           # when another face is nearer
BESIDE = 6.0            # when it is over somebody else, going sideways
BELOW = 3.0             # when it is lower than the speaker's face
HAIR = 8.0              # hiding all of somebody's hair (the speaker's own: half)
NO_TAIL = 15.0          # per balloon no tail can connect to its speaker
FINALISTS = 12          # arrangements whose tails are tried


class Face(NamedTuple):
    box: Tuple[float, float, float, float]
    weight: float
    points: Tuple[Tuple[float, float], ...]


def make_faces(boxes: Sequence[Tuple[float, float, float, float]]) -> List[Face]:
    """Faces weighted by size (background faces matter less)."""
    area = [(b[2] - b[0]) * (b[3] - b[1]) for b in boxes]
    out = []
    for b, a in zip(boxes, area):
        pts = tuple((b[0] + (b[2] - b[0]) * (i + 0.5) / SAMPLES, b[1] + (b[3] - b[1]) * (j + 0.5) / SAMPLES)
                    for i in range(SAMPLES) for j in range(SAMPLES))
        out.append(Face(b, math.sqrt(a / max(area)), pts))
    return out


def tail_length(w: float, h: float, page: dict) -> float:
    return TAIL * min(w / 100 * page["width"], h / 100 * page["height"]) / page["height"] * 100


def covered(el: dict, faces: Sequence[Face], page: dict) -> float:
    """How much of the faces a balloon hides: the weighted sum of each face's
    hidden fraction. The body is an ellipse; the tail, a narrow box."""
    w, h = el["width"], el["height"]
    rx, ry = w / 2 * EDGE, h / 2 * EDGE
    if rx <= 0 or ry <= 0:
        return 0.0
    cx, cy = el["x"] + w / 2, el["y"] + h / 2
    t = tail_length(w, h, page)
    tx = t * page["height"] / page["width"] / 2
    side = el.get("tailPosition")
    t0, t1 = {"top": (cy, el["y"] + h + t), "bottom": (el["y"] - t, cy)}.get(side, (cy, cy))
    total = 0.0
    for f in faces:
        x0, y0, x1, y1 = f.box
        if x0 > cx + rx or x1 < cx - rx or y0 > max(cy + ry, t1) or y1 < min(cy - ry, t0):
            continue
        hit = sum(1 for px, py in f.points
                  if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1
                  or (abs(px - cx) <= tx and t0 <= py <= t1))
        total += f.weight * hit / len(f.points)
    return total


FINE = 15               # points per side for the final before/after comparison


def hidden(els: Sequence[dict], faces: Sequence[Face], page: dict) -> float:
    """What all balloons together hide of the faces (each spot counted once)."""
    total = 0.0
    for f in faces:
        x0, y0, x1, y1 = f.box
        fine = [Face((px, py, px, py), 1.0, ((px, py),))
                for px, py in ((x0 + (x1 - x0) * (i + 0.5) / FINE, y0 + (y1 - y0) * (j + 0.5) / FINE)
                               for i in range(FINE) for j in range(FINE))]
        total += f.weight * sum(any(covered(el, (p,), page) for el in els) for p in fine) / len(fine)
    return total


def _follows(a: dict, b: dict, ltr: bool) -> bool:
    """b reads after a and doesn't overlap it."""
    ox = min(a["x"] + a["width"], b["x"] + b["width"]) - max(a["x"], b["x"]) + GAP
    oy = min(a["y"] + a["height"], b["y"] + b["height"]) - max(a["y"], b["y"]) + GAP
    if ox > 0 and oy > 0:
        return False
    low = min(a["height"], b["height"])
    if oy - GAP >= 0.5 * low - 1e-6:        # side by side: on the reading side, not mostly above
        return (b["x"] > a["x"]) is ltr and b["y"] > a["y"] - 0.5 * low
    # below
    return b["y"] >= a["y"] + a["height"] / 2 and b["y"] + b["height"] > a["y"] + a["height"]


def _apart(a: dict, b: dict) -> bool:
    return (a["x"] + a["width"] + GAP <= b["x"] or b["x"] + b["width"] + GAP <= a["x"]
            or a["y"] + a["height"] + GAP <= b["y"] or b["y"] + b["height"] + GAP <= a["y"])


def gap(el: dict, box: Tuple[float, float, float, float], page: dict) -> float:
    """Distance between a balloon's box and another box, in px of a 600 px wide page."""
    unit = page["width"] / 600
    dx = max(box[0] - el["x"] - el["width"], el["x"] - box[2], 0.0) / 100 * page["width"]
    dy = max(box[1] - el["y"] - el["height"], el["y"] - box[3], 0.0) / 100 * page["height"]
    return math.hypot(dx, dy) / unit


def _hair(box: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    w, h = box[2] - box[0], box[3] - box[1]
    return box[0] - 0.2 * w, box[1] - 0.5 * h, box[2] + 0.2 * w, box[1]


def _head(box: Tuple[float, float, float, float]) -> Tuple[float, float, float, float]:
    """A face with its hair."""
    return box[0], box[1] - 0.35 * (box[3] - box[1]), box[2], box[3]


def _speaker_cost(el: dict, own: int, faces: Sequence[Face], hair: Sequence[Face], page: dict) -> float:
    """What a place costs for being away from the speaker's face ``own``,
    nearer to somebody else's, or over hair."""
    box = faces[own].box
    here = gap(el, _head(box), page)
    cx, cy = el["x"] + el["width"] / 2, el["y"] + el["height"] / 2
    aside = abs(cx - (box[0] + box[2]) / 2)
    cost = NEAR * here + (BELOW if cy > box[3] else 0.0)
    for i, f in enumerate(faces):
        if i != own:
            cost += f.weight * (NEARER * (gap(el, _head(f.box), page) < here - 1)
                                + BESIDE * (abs(cx - (f.box[0] + f.box[2]) / 2) < aside))
    for i, f in enumerate(hair):
        cost += HAIR * (0.5 if i == own else 1.0) * covered(el, (f,), page)
    return cost


def _places(el: dict, shapes: Sequence[Tuple[float, Dict]], faces, room, page,
            own: Optional[int] = None) -> List[Tuple[float, dict]]:
    """(cost, placed balloon) for every shape at every grid position, cheapest
    first; ``own``: the speaker's face."""
    hair = [Face(b, f.weight, p) for f in faces for b, _, p in make_faces([_hair(f.box)])] if own is not None else ()
    left, top, right, bottom = room
    main = max(faces, key=lambda f: f.weight).box
    main_y = (main[1] + main[3]) / 2
    out: List[Tuple[float, dict]] = []
    for penalty, shape in shapes:
        w, h = shape["width"], shape["height"]
        t = tail_length(w, h, page)
        fx, fy = right - left - w, bottom - top - h - t
        if fx < -1e-6 or fy < -1e-6:
            continue
        for i in range(GRID_X if fx > 0.5 else 1):
            x = left + max(0.0, fx) * i / max(1, GRID_X - 1)
            for j in range(GRID_Y if fy > 0.5 else 1):
                y = top + max(0.0, fy) * j / max(1, GRID_Y - 1)
                cand = dict(el, **shape)
                below = y + h / 2 > main_y
                if el.get("tailPosition") in ("top", "bottom"):
                    # 'bottom' draws the tail above the balloon (see AGENTS.md)
                    cand["tailPosition"] = "bottom" if below else "top"
                cand["x"] = round(x, 2)
                cand["y"] = round(y + (t if below else 0.0), 2)
                cost = 100 * covered(cand, faces, page) + penalty \
                    + (0.03 if own is None else 0.01) * math.hypot(cand["x"] - el["x"], cand["y"] - el["y"])
                if own is not None:
                    cost += _speaker_cost(cand, own, faces, hair, page)
                out.append((cost, cand))
    return sorted(out, key=lambda c: c[0])


def arrange(els: List[dict], shapes: List[Sequence[Tuple[float, Dict]]], faces: List[Face],
            room: Tuple[float, float, float, float], page: dict, reading: str,
            speakers: Optional[Sequence[Optional[int]]] = None,
            untailed: Optional[Callable] = None) -> Optional[List[dict]]:
    """New placements for a panel's balloons (in reading order) that hide
    less of the faces than the current ones, or None. With ``speakers`` (each
    balloon's speaker's index in ``faces``, or None) also placements that
    hide no more but are nearer to their speakers; ``untailed(balloons)``
    counts those no tail connects to their speaker."""
    own = list(speakers or [None] * len(els))
    placed_by_speaker = any(i is not None for i in own)
    now = sum(covered(el, faces, page) for el in els)
    if now <= 0 and not placed_by_speaker:
        return None
    beam = NEAR_BEAM if placed_by_speaker else BEAM
    states: List[Tuple[float, List[dict]]] = [(0.0, [])]
    for el, options, who in zip(els, shapes, own):
        places = _places(el, options, faces, room, page, who)
        grown = []
        for cost, placed in states:
            kept = 0
            for c, cand in places:
                if not all(_follows(p, cand, reading == "ltr") for p in placed):
                    continue
                grown.append((cost + c, placed + [cand]))
                kept += 1
                if kept >= beam:
                    break
        if not grown:
            return None
        grown.sort(key=lambda s: s[0])
        states = grown[:beam]
    before = hidden(els, faces, page)
    if not placed_by_speaker:
        best = states[0][1]
        return best if hidden(best, faces, page) < before - 0.01 else None

    def tails(balloons) -> float:
        return NO_TAIL * untailed(balloons) if untailed else 0.0

    finalists = []
    for cost, b in states:
        hides = hidden(b, faces, page)
        if hides <= before + 0.01:
            finalists.append((cost + tails(b), hides, b))
            if len(finalists) >= FINALISTS:
                break
    if not finalists:
        return None
    cost, _, best = min(finalists, key=lambda f: f[0])
    stay = tails(els) + 100 * now
    for el, who, options in zip(els, own, shapes):
        stay += options[0][0]
        if who is not None:
            hair = [Face(b, f.weight, p) for f in faces for b, _, p in make_faces([_hair(f.box)])]
            stay += _speaker_cost(el, who, faces, hair, page)
    return best if cost < stay - 1 else None
