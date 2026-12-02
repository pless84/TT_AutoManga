"""Optional face detection, so auto balloons can keep faces clear.

Runs a YOLOv8 face detector exported to ONNX (input 1x3x640x640, output
1x5x8400) from ``data/models/face-detector/model.onnx``. It is never
downloaded: ``scripts/export_face_detector.py`` converts a
``face_yolov8*.pt`` such as the one SwarmUI keeps in ``Models/yolov8``.
Without the model, onnxruntime or numpy there are simply no faces, and page
assembly works as it does without this module. Nothing here raises: a picture that can't be looked at
has no known faces (remembered, so it is tried once per run). Faces found are
kept through restarts (answers.py).
"""
import functools
import logging
import threading
import time
from collections import OrderedDict
from typing import List, NamedTuple, Optional, Tuple

from . import answers
from .core.config import DATA_DIR

logger = logging.getLogger(__name__)

MODEL_PATH = DATA_DIR / "models" / "face-detector" / "model.onnx"
DETECTION = 1               # raise when _detect changes: answers on disk are then worked out again
SIZE = 640
MIN_CONFIDENCE = 0.4
MAX_IOU = 0.5
MAX_FACES = 12
MAX_CACHED = 4096
MAX_SPECS = 5000            # pages of one request (pages.replace_pages)
MAX_WARM_SECONDS = 60       # detection time of one request; later pictures are built without faces

Box = Tuple[float, float, float, float]     # x0, y0, x1, y1 in fractions of the picture


class Faces(NamedTuple):
    width: int
    height: int
    boxes: List[Box]


_lock = threading.Lock()            # the cache
_detect_lock = threading.Lock()     # loading the model and detecting: one at a time
_session = None
_session_stamp: Optional[tuple] = None
_cache: "OrderedDict[tuple, Faces]" = OrderedDict()     # (model, file stamp) → faces


def _model_stamp() -> Optional[tuple]:
    try:
        st = MODEL_PATH.stat()
        return str(MODEL_PATH), st.st_mtime_ns, st.st_size
    except OSError:
        return None


def _load(stamp: tuple):
    """The session for this model file; None when it can't be loaded (tried
    once per file)."""
    global _session, _session_stamp
    if _session_stamp != stamp:
        _session, _session_stamp = None, stamp
        try:
            import numpy  # noqa: F401
            import onnxruntime as ort
            sess = ort.InferenceSession(str(MODEL_PATH), providers=["CPUExecutionProvider"])
            shape = list(sess.get_inputs()[0].shape)
            if shape[-2:] != [SIZE, SIZE]:
                raise ValueError(f"unexpected input shape {shape}")
            _session = sess
            logger.info("loaded face detector %s", MODEL_PATH)
        except Exception as e:
            logger.warning("no face detection: %s", e)
    return _session


def _run(session, img):
    """Raw detections (cx, cy, w, h, confidence) in letterboxed pixels."""
    import numpy as np
    x = np.asarray(img, np.float32).transpose(2, 0, 1)[None] / 255.0
    out = session.run(None, {session.get_inputs()[0].name: x})[0][0].T
    return [[float(v) for v in row[:5]] for row in out[out[:, 4] >= MIN_CONFIDENCE]]


def _iou(a: Box, b: Box) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - w * h)


def _detect(session, img) -> Faces:
    from PIL import Image
    iw, ih = img.size
    k = SIZE / max(iw, ih)
    w, h = max(1, round(iw * k)), max(1, round(ih * k))
    ox, oy = (SIZE - w) // 2, (SIZE - h) // 2
    canvas = Image.new("RGB", (SIZE, SIZE), (114, 114, 114))
    canvas.paste(img.convert("RGB").resize((w, h), Image.BILINEAR), (ox, oy))
    boxes: List[Box] = []
    for cx, cy, bw, bh, _ in sorted(_run(session, canvas), key=lambda r: -r[4]):
        box = (max(0.0, (cx - bw / 2 - ox) / w), max(0.0, (cy - bh / 2 - oy) / h),
               min(1.0, (cx + bw / 2 - ox) / w), min(1.0, (cy + bh / 2 - oy) / h))
        if box[2] > box[0] and box[3] > box[1] and all(_iou(box, b) < MAX_IOU for b in boxes):
            boxes.append(box)
        if len(boxes) >= MAX_FACES:
            break
    return Faces(iw, ih, boxes)


NONE = Faces(0, 0, [])


def _cached(key) -> Optional[Faces]:
    with _lock:
        hit = _cache.get(key)
        if hit is not None:
            _cache.move_to_end(key)
        return hit


def _remember(key, found: Optional[Faces]) -> Optional[Faces]:
    if found is not None:
        with _lock:
            _cache[key] = found
            while len(_cache) > MAX_CACHED:
                _cache.popitem(last=False)
    return found


def _asked(key) -> list:
    """What an answer on disk depends on: the files and how they are looked at."""
    return [key, DETECTION, SIZE, MIN_CONFIDENCE, MAX_IOU, MAX_FACES]


def _stored(key) -> Optional[Faces]:
    """An earlier run's answer (a picture that couldn't be looked at is not
    kept: the next run tries again)."""
    try:
        width, height, boxes = answers.get("faces", _asked(key))
        found = Faces(int(width), int(height), [tuple(float(v) for v in b) for b in boxes])
        return found if all(len(b) == 4 for b in found.boxes) else None
    except (TypeError, ValueError):         # nothing stored
        return None


def faces_of(src: str, detect: bool = True) -> Optional[Faces]:
    """The faces of an image ref (asset or archive URL; cached per file), or
    None when they are unknown. ``detect=False`` only looks in the cache."""
    try:
        stamp = _model_stamp()
        if stamp is None:
            return None
        from .render.resolve import cached_resolver, ref_stamp
        from .storage.asset_store import asset_store
        file = ref_stamp(src, asset_store)
        if file is None:        # data: URLs and unknown refs
            return None
        key = (stamp, file)
        found = _cached(key) or _remember(key, _stored(key))
        if found is None and detect:
            with _detect_lock:
                found = _cached(key)        # another request may have looked meanwhile
                if found is None:
                    found = NONE
                    try:
                        session = _load(stamp)
                        img = cached_resolver(asset_store)(src) if session else None
                        if img is not None:
                            found = _detect(session, img)
                            answers.put("faces", _asked(key), found)
                    except Exception as e:
                        logger.warning("face detection failed for %s: %s", src, e)
                    _remember(key, found)
        return None if found is NONE else found
    except Exception as e:
        logger.warning("face detection failed: %s", e)
        return None


def known_faces(src: str) -> Optional[Faces]:
    """faces_of for use under a project lock: never detects."""
    return faces_of(src, detect=False)


def detect_first(handler=None, *, specs=None, warm=None):
    """For page-building endpoints: look for faces and speakers in the panels
    about to be used, and place the balloons, BEFORE the handler (and its
    project lock) runs, so all the slow parts are remembered by then.
    ``specs(project, req)``: the page specs the request builds (default: its
    own, or its ``add`` entries). ``warm(**kwargs)``: does all that itself
    instead (warm_reletter)."""
    if handler is None:
        return functools.partial(detect_first, specs=specs, warm=warm)

    @functools.wraps(handler)
    def wrapper(*args, **kwargs):
        try:
            if _model_stamp() is not None:
                if warm is not None:
                    warm(**kwargs)
                else:
                    _warm(kwargs["project_id"], kwargs["req"], specs)
        except Exception as e:
            logger.debug("page not prepared: %s", e)
        return handler(*args, **kwargs)
    return wrapper


def _warm(project_id: str, req, specs_of=None) -> None:
    from .storage.manager import storage
    specs = getattr(req, "add", None) or [req]
    if len(specs) > MAX_SPECS:
        return              # the handler refuses it
    wanted = None           # every panel (plan-pages)
    if all(hasattr(s, "panel_ids") for s in specs):
        wanted = {p for s in specs if _auto(s) for p in s.panel_ids}
        if not wanted:
            return
    elif not _auto(req) or not getattr(req, "apply", False):
        return
    project = storage.load_project(project_id) or {}
    panels = [p for p in project.get("panels", []) if p.get("image") and p.get("dialogue")
              and (wanted is None or p.get("id") in wanted)]
    until = time.monotonic() + MAX_WARM_SECONDS
    for panel in panels:
        if time.monotonic() > until:
            logger.warning("face detection stopped after %d s", MAX_WARM_SECONDS)
            break
        faces_of(panel["image"])
    asked = [s for s in specs if _auto(s) and _option(s, "aimTails")]
    if asked:
        _warm_people(project, panels if wanted is None else
                     [p for p in panels if p.get("id") in {i for s in asked for i in s.panel_ids}])
    if panels:
        _warm_pages(project, specs_of(project, req) if specs_of else
                    (s.model_dump() for s in specs if _auto(s) and hasattr(s, "model_dump")))


def warm_reletter(project_id: str, page_id: str, req, **_) -> None:
    """detect_first for re-lettering a page: its panels' faces and speakers,
    then the balloon placements (assembly.reletter_page on a copy)."""
    import copy
    from .assembly import page_panels, reletter_page
    from .speakers import known_faces_by_name
    from .storage.manager import storage
    if not _auto(req):
        return
    project = storage.load_project(project_id) or {}
    page = next((p for p in project.get("composerPages", []) if p.get("id") == page_id), None)
    if page is None:
        return
    panels = [p for _, p in page_panels(page, project) if p.get("dialogue")]
    until = time.monotonic() + MAX_WARM_SECONDS
    for panel in panels:
        if time.monotonic() > until:
            logger.warning("face detection stopped after %d s", MAX_WARM_SECONDS)
            break
        faces_of(panel["image"])
    if _option(req, "aimTails"):
        _warm_people(project, panels)
    if panels:
        try:
            reletter_page(copy.deepcopy(page), project, known_faces, known_faces_by_name,
                          getattr(req, "bubbles", None) or {})
        except Exception as e:      # the handler reports it
            logger.debug("page not prepared: %s", e)


def _warm_people(project: dict, panels: list) -> None:
    from . import speakers
    from .assembly import block_reader, names_a_speaker
    blocks = block_reader(project)
    until = time.monotonic() + speakers.MAX_WARM_SECONDS
    for panel in panels:
        if not speakers.available():
            return
        if time.monotonic() > until:
            logger.warning("recognising characters stopped after %d s", speakers.MAX_WARM_SECONDS)
            return
        if len(speakers.characters(panel)) == 1 or names_a_speaker(project, panel, blocks):
            speakers.faces_by_name(project, panel, known_faces(panel["image"]), ask=True, until=until)


def _warm_pages(project: dict, specs) -> None:
    """Build the pages once, for the balloon placements assembly remembers."""
    from .assembly import build_page
    from .speakers import known_faces_by_name
    until = time.monotonic() + MAX_WARM_SECONDS
    for spec in specs:
        if time.monotonic() > until:
            logger.warning("placing balloons stopped after %d s", MAX_WARM_SECONDS)
            return
        try:
            build_page(spec, project, known_faces, known_faces_by_name, until)
        except Exception as e:      # the handler reports it
            logger.debug("page not prepared: %s", e)


def _option(spec, name: str) -> bool:
    return bool((getattr(spec, "bubbles", None) or {}).get(name, True))


def _auto(spec) -> bool:
    opts = getattr(spec, "bubbles", None) or {}
    return opts.get("mode", "auto") != "none" and (_option(spec, "avoidFaces") or _option(spec, "aimTails"))
