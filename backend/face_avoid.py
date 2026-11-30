"""Where to put a panel's balloons so they leave faces clear (pure geometry;
all boxes in % of the page unless noted)."""
import math
from typing import Dict, List, NamedTuple, Optional, Sequence, Tuple

GRID_X, GRID_Y = 11, 17
SAMPLES = 5             # a face is checked at SAMPLES x SAMPLES points
BEAM = 40               # partial placements kept per balloon
GAP = 0.5
TAIL = 0.144            # bubbles.draw_bubble: 0.12 * 1.2 of the shorter side
EDGE = 1.06             # the balloon's outline keeps this much clear of a face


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


def _places(el: dict, shapes: Sequence[Tuple[float, Dict]], faces, room, page) -> List[Tuple[float, dict]]:
    """(cost, placed balloon) for every shape at every grid position, cheapest first."""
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
                    + 0.03 * math.hypot(cand["x"] - el["x"], cand["y"] - el["y"])
                out.append((cost, cand))
    return sorted(out, key=lambda c: c[0])


def arrange(els: List[dict], shapes: List[Sequence[Tuple[float, Dict]]], faces: List[Face],
            room: Tuple[float, float, float, float], page: dict, reading: str) -> Optional[List[dict]]:
    """New placements for a panel's balloons (in reading order) that hide
    less of the faces than the current ones, or None."""
    now = sum(covered(el, faces, page) for el in els)
    if now <= 0:
        return None
    states: List[Tuple[float, List[dict]]] = [(0.0, [])]
    for el, options in zip(els, shapes):
        places = _places(el, options, faces, room, page)
        grown = []
        for cost, placed in states:
            kept = 0
            for c, cand in places:
                if not all(_follows(p, cand, reading == "ltr") for p in placed):
                    continue
                grown.append((cost + c, placed + [cand]))
                kept += 1
                if kept >= BEAM:
                    break
        if not grown:
            return None
        grown.sort(key=lambda s: s[0])
        states = grown[:BEAM]
    best = states[0][1]
    return best if hidden(best, faces, page) < hidden(els, faces, page) - 0.01 else None
