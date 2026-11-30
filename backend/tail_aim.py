"""Where a balloon's pointed tail (``tailTip``) should end so it names its
speaker: aimed at the speaker's face, stopping short of it (pure geometry;
boxes in % of the page)."""
import math
from typing import Dict, List, Optional, Sequence, Tuple

from .render.bubbles import TIP_MAX, TIP_MIN

Box = Tuple[float, float, float, float]

# sizes in px of a 600 px wide page
MIN_LENGTH = 10.0       # a shorter tail doesn't show
LONG = 90.0             # a longer way to the face is only partly drawn
CLEAR = 4.0             # kept between the tip and the face
STEP = 3.0
MAX_STEPS = 400         # points checked along one way, however long
STEEP = 0.45            # cosine between a tail and the outline's normal: flatter looks like a glitch
# points of a face box aimed at, best first: mouth, chin, cheeks, jaw, hair
TARGETS = ((0.5, 0.8), (0.5, 1.1), (0.15, 0.7), (0.85, 0.7), (0.2, 1.1), (0.8, 1.1), (0.5, 0.0))


def _in_ellipse(el: dict, x: float, y: float, sx: float, sy: float) -> bool:
    rx, ry = el["width"] * sx / 2, el["height"] * sy / 2
    if rx <= 0 or ry <= 0:
        return False
    return ((x - el["x"] * sx - rx) / rx) ** 2 + ((y - el["y"] * sy - ry) / ry) ** 2 <= 1


def tail_tip(el: dict, face: Box, other_faces: Sequence[Box], other_balloons: Sequence[dict],
             room: Box, page: dict) -> Optional[Dict[str, float]]:
    """``tailTip`` for a balloon whose speaker has this face, or None when no
    tail could show it: too close, or past another face or balloon."""
    sx, sy = page["width"] / 100, page["height"] / 100
    unit = page["width"] / 600
    w, h = el["width"] * sx, el["height"] * sy
    if not all(math.isfinite(v) for v in (unit, sy, w, h, el["x"], el["y"], *face, *room)) \
            or unit <= 0 or sy <= 0 or w <= 0 or h <= 0:
        return None
    cx, cy = el["x"] * sx + w / 2, el["y"] * sy + h / 2

    def px(b: Box) -> Box:
        return b[0] * sx, b[1] * sy, b[2] * sx, b[3] * sy

    fx0, fy0, fx1, fy1 = px(face)
    others = [px(b) for b in other_faces]
    rx0, ry0, rx1, ry1 = px(room)

    def inside(box: Box, x: float, y: float) -> bool:
        return box[0] <= x <= box[2] and box[1] <= y <= box[3]

    def in_the_way(x: float, y: float, balloons: bool = True) -> bool:
        return any(inside(b, x, y) for b in others) or balloons and any(
            _in_ellipse(b, x, y, sx, sy) for b in other_balloons)

    best: Optional[Tuple[float, Dict[str, float]]] = None
    for rank, (u, v) in enumerate(TARGETS):
        tx, ty = fx0 + u * (fx1 - fx0), fy0 + v * (fy1 - fy0)
        dist = math.hypot(tx - cx, ty - cy)
        if dist < 1e-6:
            continue
        dx, dy = (tx - cx) / dist, (ty - cy) / dist
        edge = 1 / math.hypot(dx / (w / 2), dy / (h / 2))      # the balloon's outline
        nx, ny = dx * edge / (w / 2) ** 2, dy * edge / (h / 2) ** 2
        steep = (dx * nx + dy * ny) / math.hypot(nx, ny)
        if steep < STEEP:
            continue
        # the first point of the way that is in the face, near a balloon or off the panel
        stop, blocked = dist, False
        n = max(1, int(min(MAX_STEPS, (dist - edge) / (STEP * unit))))
        for i in range(n + 1):
            s = edge + (dist - edge) * i / n
            x, y = cx + dx * s, cy + dy * s
            if in_the_way(x, y, s > edge):
                blocked = True
                break
            if inside((fx0, fy0, fx1, fy1), x, y):
                stop = min(stop, s - CLEAR * unit)
                break
            if not inside((rx0, ry0, rx1, ry1), x, y):
                stop = min(stop, s)
        shortest = MIN_LENGTH * unit / steep        # sticks out far enough to be seen
        if blocked or dist < edge + shortest:
            continue
        length = stop - edge
        if length > LONG * unit:
            length = max(LONG * unit, 0.6 * length)
        s = edge + max(length, shortest)
        x, y = cx + dx * s, cy + dy * s
        if not inside((rx0, ry0, rx1, ry1), x, y) or any(
                in_the_way(cx + dx * t, cy + dy * t) for t in (stop + (s - stop) * i / 8 for i in range(1, 9))):
            continue
        fx, fy = (x - cx) / w, (y - cy) / h       # from the centre, in balloon sizes
        k = min(1.0, *((TIP_MAX - 0.5) / abs(f) for f in (fx, fy) if f))
        tip = {"x": round(0.5 + fx * k, 3), "y": round(0.5 + fy * k, 3)}
        cost = 0.1 * rank + (1 - steep) + (0.5 if length < shortest else 0.0)
        if best is None or cost < best[0]:
            best = cost, tip
    return best[1] if best else None


def aim(els: List[dict], at: Sequence[Optional[int]], faces: Dict[int, Box], room: Box, page: dict) -> None:
    """Aim the tails (in place) of a panel's balloons: ``at`` is the index in
    ``faces`` of each balloon's speaker, None = unknown (left alone). A
    speaker who is not among several people, or can't be pointed at past
    them, gets no tail: a tail at the wrong person is worse."""
    for i, (el, who) in enumerate(zip(els, at)):
        if who is None:
            continue
        rest = [b for k, b in faces.items() if k != who]
        tip = None
        if who in faces:
            tip = tail_tip(el, faces[who], rest, els[:i] + els[i + 1:], room, page)
        if tip:
            el["tailTip"] = tip
        elif rest and el.get("tailPosition") in ("top", "bottom"):
            el["tailPosition"] = "left"         # draws no tail
