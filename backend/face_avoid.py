"""Where to put a panel's balloons so they leave faces clear (pure geometry;
all boxes in % of the page unless noted)."""
import heapq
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


class _Shape(NamedTuple):
    """What a balloon covers: an ellipse and a narrow box for its tail."""
    cx: float
    cy: float
    rx: float
    ry: float
    tx: float       # half the tail's width
    t0: float       # the tail's top and bottom
    t1: float
    top: float
    bottom: float


def _shape(el: dict, page: dict) -> Optional[_Shape]:
    w, h = el["width"], el["height"]
    rx, ry = w / 2 * EDGE, h / 2 * EDGE
    if rx <= 0 or ry <= 0:
        return None
    cx, cy = el["x"] + w / 2, el["y"] + h / 2
    t = tail_length(w, h, page)
    tx = t * page["height"] / page["width"] / 2
    side = el.get("tailPosition")
    t0, t1 = {"top": (cy, el["y"] + h + t), "bottom": (el["y"] - t, cy)}.get(side, (cy, cy))
    return _Shape(cx, cy, rx, ry, tx, t0, t1, min(cy - ry, t0), max(cy + ry, t1))


def _hits(s: _Shape, face: Face) -> int:
    """How many of the face's points the shape covers."""
    cx, cy, rx, ry, tx, t0, t1, top, bottom = s
    x0, y0, x1, y1 = face.box
    if x0 > cx + rx or x1 < cx - rx or y0 > bottom or y1 < top:
        return 0
    hit = 0
    for px, py in face.points:
        if ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1 or (abs(px - cx) <= tx and t0 <= py <= t1):
            hit += 1
    return hit


def _covers(s: Optional[_Shape], faces: Sequence[Face]) -> float:
    total = 0.0
    if s is not None:
        for f in faces:
            hit = _hits(s, f)
            if hit:
                total += f.weight * hit / len(f.points)
    return total


def covered(el: dict, faces: Sequence[Face], page: dict) -> float:
    """How much of the faces a balloon hides: the weighted sum of each face's
    hidden fraction. The body is an ellipse; the tail, a narrow box."""
    return _covers(_shape(el, page), faces)


FINE = 15               # points per side for the final before/after comparison


class _Hidden:
    """``hidden`` for many arrangements of the same balloons: what each one
    covers is worked out once."""

    def __init__(self, faces: Sequence[Face], page: dict):
        self.faces, self.page = faces, page
        self.masks: Dict[int, tuple] = {}       # id(balloon) → (balloon, a bit per point, per face)

    def _mask(self, el: dict) -> List[int]:
        known = self.masks.get(id(el))
        if known is None:
            s = _shape(el, self.page)
            out = []
            for f in self.faces:
                x0, y0, x1, y1 = f.box
                mask = 0
                if s is not None:
                    cx, cy, rx, ry, tx, t0, t1, top, bottom = s
                    if not (x0 > cx + rx or x1 < cx - rx or y0 > bottom or y1 < top):
                        bit = 1
                        for i in range(FINE):
                            px = x0 + (x1 - x0) * (i + 0.5) / FINE
                            near = not (px > cx + rx or px < cx - rx)
                            for j in range(FINE):
                                if near:
                                    py = y0 + (y1 - y0) * (j + 0.5) / FINE
                                    if not (py > bottom or py < top) and (
                                            ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2 <= 1
                                            or (abs(px - cx) <= tx and t0 <= py <= t1)):
                                        mask |= bit
                                bit <<= 1
                out.append(mask)
            known = self.masks[id(el)] = (el, out)      # keeps el alive, so its id stays its own
        return known[1]

    def __call__(self, els: Sequence[dict]) -> float:
        masks = [self._mask(el) for el in els]
        total = 0.0
        for k, f in enumerate(self.faces):
            union = 0
            for m in masks:
                union |= m[k]
            total += f.weight * bin(union).count("1") / (FINE * FINE)
        return total


def hidden(els: Sequence[dict], faces: Sequence[Face], page: dict) -> float:
    """What all balloons together hide of the faces (each spot counted once)."""
    return _Hidden(faces, page)(els)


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


class _Speaker:
    """What a place costs for being away from the speaker's face ``own``,
    nearer to somebody else's, or over hair."""

    def __init__(self, own: int, faces: Sequence[Face], page: dict):
        self.own, self.page = own, page
        self.box = faces[own].box
        self.head = _head(self.box)
        self.mid = (self.box[0] + self.box[2]) / 2
        self.others = [(f.weight, _head(f.box), (f.box[0] + f.box[2]) / 2) for i, f in enumerate(faces) if i != own]
        self.hair = [Face(b, f.weight, p) for f in faces for b, _, p in make_faces([_hair(f.box)])]

    def near(self, el: dict) -> float:
        here = gap(el, self.head, self.page)
        cx, cy = el["x"] + el["width"] / 2, el["y"] + el["height"] / 2
        aside = abs(cx - self.mid)
        cost = NEAR * here + (BELOW if cy > self.box[3] else 0.0)
        for weight, head, mid in self.others:
            cost += weight * (NEARER * (gap(el, head, self.page) < here - 1) + BESIDE * (abs(cx - mid) < aside))
        return cost

    def add_hair(self, cost: float, s: Optional[_Shape]) -> float:
        for i, f in enumerate(self.hair):
            cost += HAIR * (0.5 if i == self.own else 1.0) * _covers(s, (f,))
        return cost

    def cost(self, el: dict) -> float:
        return self.add_hair(self.near(el), _shape(el, self.page))


class _Places:
    """(cost, placed balloon) for every shape at every grid position, cheapest
    first (equal ones in grid order); ``speaker``: for a balloon with a known
    speaker. Costs are worked out only as far as the sequence is read: first
    come lower bounds, without what the place hides."""

    def __init__(self, el: dict, shapes: Sequence[Tuple[float, Dict]], faces, room, page,
                 speaker: Optional[_Speaker] = None):
        self.faces, self.page, self.speaker = faces, page, speaker
        self.done: List[Tuple[float, dict]] = []
        left, top, right, bottom = room
        main = max(faces, key=lambda f: f.weight).box
        main_y = (main[1] + main[3]) / 2
        tailed = el.get("tailPosition") in ("top", "bottom")
        pull = 0.03 if speaker is None else 0.01
        heap: list = []         # (bound or cost, 1 if it is the cost, grid order, place, penalty + move, near)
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
                    if tailed:
                        # 'bottom' draws the tail above the balloon (see AGENTS.md)
                        cand["tailPosition"] = "bottom" if below else "top"
                    cand["x"] = round(x, 2)
                    cand["y"] = round(y + (t if below else 0.0), 2)
                    move = pull * math.hypot(cand["x"] - el["x"], cand["y"] - el["y"])
                    near = speaker.near(cand) if speaker else 0.0
                    heap.append((penalty + move + near - 1e-6, 0, len(heap), cand, penalty, move, near))
        heapq.heapify(heap)
        self.heap = heap

    def __iter__(self):
        i = 0
        while True:
            while i >= len(self.done):
                if not self.heap:
                    return
                self._step()
            yield self.done[i]
            i += 1

    def _step(self) -> None:
        bound, final, n, cand, penalty, move, near = self.heap[0]
        if final:
            heapq.heappop(self.heap)
            self.done.append((bound, cand))
            return
        s = _shape(cand, self.page)
        cost = 100 * _covers(s, self.faces) + penalty + move
        if self.speaker is not None:
            cost += self.speaker.add_hair(near, s)
        heapq.heapreplace(self.heap, (cost, 1, n, cand, penalty, move, near))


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
    ltr = reading == "ltr"
    costs = [None if who is None else _Speaker(who, faces, page) for who in own]
    for el, options, speaker in zip(els, shapes, costs):
        places = _Places(el, options, faces, room, page, speaker)
        grown: List[Tuple[float, List[dict]]] = []
        cheapest: List[float] = []      # the beam's costs so far, negated (a heap: the dearest first)
        follows: Dict[Tuple[int, int], bool] = {}
        for cost, placed in states:
            kept = 0
            for n, (c, cand) in enumerate(places):
                total = cost + c
                if len(cheapest) >= beam and total >= -cheapest[0]:
                    break               # neither this place nor a dearer one gets into the beam
                ok = True
                for p in placed:
                    key = (id(p), n)
                    ok = follows.get(key)
                    if ok is None:
                        ok = follows[key] = _follows(p, cand, ltr)
                    if not ok:
                        break
                if not ok:
                    continue
                grown.append((total, placed + [cand]))
                if len(cheapest) < beam:
                    heapq.heappush(cheapest, -total)
                else:
                    heapq.heapreplace(cheapest, -total)
                kept += 1
                if kept >= beam:
                    break
        if not grown:
            return None
        grown.sort(key=lambda s: s[0])
        states = grown[:beam]
    hides_of = _Hidden(faces, page)
    before = hides_of(els)
    if not placed_by_speaker:
        best = states[0][1]
        return best if hides_of(best) < before - 0.01 else None

    def tails(balloons) -> float:
        return NO_TAIL * untailed(balloons) if untailed else 0.0

    finalists = []
    for cost, b in states:
        hides = hides_of(b)
        if hides <= before + 0.01:
            finalists.append((cost + tails(b), hides, b))
            if len(finalists) >= FINALISTS:
                break
    if not finalists:
        return None
    cost, _, best = min(finalists, key=lambda f: f[0])
    stay = tails(els) + 100 * now
    for el, speaker, options in zip(els, costs, shapes):
        stay += options[0][0]
        if speaker is not None:
            stay += speaker.cost(el)
    return best if cost < stay - 1 else None
