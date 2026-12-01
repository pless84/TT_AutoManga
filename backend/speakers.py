"""Which face in a panel's picture belongs to which character, so balloon
tails can point at their speaker.

A panel with one character and one (clearly largest) face needs no help.
Otherwise a vision model is asked, if one is configured
(``settings.api.visionModel``, on the same OpenAI-compatible endpoint as the
text model; empty = never): it sees the picture with its faces numbered, and
the characters' descriptions. Answers are cached per picture and kept
through restarts (answers.py). Nothing here
raises: unknown people are None, and tails then stay as they were.
"""
import base64
import io
import json
import logging
import math
import re
import threading
import time
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

import httpx

from . import answers
from .core.config import settings
from .faces import Faces
from .prompting import resolve_blocks

logger = logging.getLogger(__name__)

QUESTION = 1            # raise when _ask changes: answers on disk are then asked for again
SIDE = 768              # longest side of the picture sent
MAX_PEOPLE = 6
MAX_DESCRIPTION = 300
MAX_TOKENS = 1500       # room for a thinking model; the answer itself is tiny
MAX_CACHED = 4096
MAX_WARM_SECONDS = 90   # one request's questions; later pictures keep plain tails
TIMEOUT = 60.0          # one question, retry included (the first one may load the model)
RETRY_AFTER = 60.0      # seconds without questions after a failed one
MAIN_FACE = 2.0         # a sole character's face is this much larger than the next

_lock = threading.Lock()            # the cache
_ask_lock = threading.Lock()        # one question at a time
_cache: "OrderedDict[tuple, Dict[str, int]]" = OrderedDict()
_failed_at: Optional[float] = None


def characters(panel: dict) -> List[str]:
    """A panel's character names, each once."""
    out: "OrderedDict[str, str]" = OrderedDict()
    for c in panel.get("characters") or []:
        if isinstance(c, str) and c.strip():
            out.setdefault(c.strip().casefold(), c.strip())
    return list(out.values())


def _area(box) -> float:
    return (box[2] - box[0]) * (box[3] - box[1])


def faces_by_name(project: dict, panel: dict, faces: Optional[Faces],
                  ask: bool = False, until: Optional[float] = None) -> Optional[Dict[str, int]]:
    """``{casefolded name: index in faces.boxes}`` of the recognised
    characters, or None when nobody is known. A name missing from a dict was
    looked for and not found. ``ask=False`` only uses earlier answers;
    ``until`` (time.monotonic) is when asking must be over."""
    try:
        names = characters(panel)
        if not faces or not faces.boxes or not names:
            return None
        if len(names) == 1:
            order = sorted(range(len(faces.boxes)), key=lambda i: -_area(faces.boxes[i]))
            if len(order) == 1 or _area(faces.boxes[order[0]]) >= MAIN_FACE * _area(faces.boxes[order[1]]):
                return {names[0].casefold(): order[0]}
        return _recognised(project, panel, faces, names, ask, until)
    except Exception as e:
        logger.warning("characters not recognised: %s", e)
        return None


def _recognised(project, panel, faces, names, ask, until) -> Optional[Dict[str, int]]:
    from .render.resolve import ref_stamp
    from .storage.asset_store import asset_store
    model = (settings.api.visionModel or "").strip()
    if not model or len(names) > MAX_PEOPLE:
        return None
    blocks = resolve_blocks(project)
    people = tuple((n, blocks.get(n.lower(), "")[:MAX_DESCRIPTION]) for n in names)
    if not any(d for _, d in people):       # a name alone tells the model nothing
        return None
    stamp = ref_stamp(panel.get("image"), asset_store)
    if stamp is None:
        return None
    endpoint, api_key = settings.api.endpoint.strip().rstrip("/"), (settings.api.api_key or "").strip()
    key = (endpoint, model, stamp, tuple(faces.boxes), people)
    found = _cached(key)
    if found is None:
        found = _remember(key, _stored(key, names, len(faces.boxes)))
    if found is None and ask:
        until = min(until or math.inf, time.monotonic() + TIMEOUT)
        if not _ask_lock.acquire(timeout=max(0.0, until - time.monotonic())):
            return None
        try:
            found = _cached(key)
            if found is None and not _resting() and time.monotonic() < until:
                found = _ask(endpoint, api_key, model, panel["image"], faces, people, until)
                if found is not None:
                    _remember(key, found)
                    answers.put("people", [QUESTION, key], found)
        finally:
            _ask_lock.release()
    return found or None


def _remember(key, found: Optional[Dict[str, int]]) -> Optional[Dict[str, int]]:
    if found is not None:
        with _lock:
            _cache[key] = found
            while len(_cache) > MAX_CACHED:
                _cache.popitem(last=False)
    return found


def _stored(key, names: List[str], n: int) -> Optional[Dict[str, int]]:
    """An earlier run's answer."""
    found = answers.get("people", [QUESTION, key])
    known = {name.casefold() for name in names}
    if isinstance(found, dict) and all(
            k in known and isinstance(v, int) and not isinstance(v, bool) and 0 <= v < n for k, v in found.items()):
        return found
    return None


def _cached(key) -> Optional[Dict[str, int]]:
    with _lock:
        hit = _cache.get(key)
        if hit is not None:
            _cache.move_to_end(key)
        return hit


def _resting() -> bool:
    return _failed_at is not None and time.monotonic() - _failed_at < RETRY_AFTER


def available() -> bool:
    """A question could be asked now."""
    return bool((settings.api.visionModel or "").strip()) and not _resting()


def _numbered(src: str, faces: Faces) -> Optional[str]:
    """The picture with its faces boxed and numbered, as a JPEG data URL."""
    from PIL import Image, ImageDraw, ImageFont
    from .render.resolve import cached_resolver
    from .storage.asset_store import asset_store
    img = cached_resolver(asset_store)(src)
    if img is None:
        return None
    k = min(1.0, SIDE / max(img.size))
    img = img.convert("RGB").resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.BILINEAR)
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(24)
    for n, b in enumerate(faces.boxes, 1):
        x0, y0 = b[0] * img.width, b[1] * img.height
        d.rectangle((x0, y0, b[2] * img.width, b[3] * img.height), outline="red", width=3)
        d.text((x0, max(0, y0 - 28)), str(n), fill="yellow", font=font, stroke_width=3, stroke_fill="black")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _ask(endpoint: str, api_key: str, model: str, src: str, faces: Faces,
         people: Tuple[Tuple[str, str], ...], until: float) -> Optional[Dict[str, int]]:
    """The vision model's answer ({} = nobody); None when it can't be asked
    (nor are others, for RETRY_AFTER) or its answer can't be read."""
    global _failed_at
    picture = _numbered(src, faces)
    if picture is None:
        return None
    n = len(faces.boxes)
    names = [name for name, _ in people]
    text = "Faces in this comic panel are marked with numbered red boxes (number above the box). Who is who?\n" \
        + "\n".join(f"{name}: {desc}" for name, desc in people) \
        + f"\nAnswer with JSON only: for each name the box number (1-{n}), or 0 if that character's face is not marked."
    body = {"model": model, "temperature": 0, "max_tokens": MAX_TOKENS,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": picture}}, {"type": "text", "text": text}]}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "who", "strict": True, "schema": {
                    "type": "object", "properties": {name: {"type": "integer"} for name in names},
                    "required": names, "additionalProperties": False}}}}
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    url = f"{endpoint}/chat/completions"
    try:
        content = _within(until, lambda: _post(url, headers, body, until))
    except Exception as e:      # its text may hold the key or a URL with credentials
        _failed_at = time.monotonic()
        code = getattr(getattr(e, "response", None), "status_code", "")
        logger.warning("vision model %s not asked: %s %s", model, type(e).__name__, code)
        return None
    _failed_at = None
    return parse(content, names, n)


def _post(url: str, headers: dict, body: dict, until: float) -> str:
    with httpx.Client(timeout=max(1.0, until - time.monotonic()), trust_env=False) as http:
        r = http.post(url, json=body, headers=headers)
        if r.status_code in (400, 422):     # an endpoint without structured output
            r = http.post(url, json={k: v for k, v in body.items() if k != "response_format"}, headers=headers)
        r.raise_for_status()
        choice = r.json()["choices"][0]
        if choice.get("finish_reason") == "length":
            return ""                       # cut off: not an answer
        return choice["message"]["content"] or ""


def _within(until: float, work):
    """work() on a thread of its own, given up at ``until`` (httpx only limits
    each read, so a trickling server could hold a request for ever)."""
    result: list = []

    def run():
        try:
            result.append((work(), None))
        except Exception as e:
            result.append((None, e))

    t = threading.Thread(target=run, name="vision-model", daemon=True)
    t.start()
    t.join(max(0.0, until - time.monotonic()))
    if not result:
        raise TimeoutError
    value, error = result[0]
    if error is not None:
        raise error
    return value


def parse(content: str, names: List[str], n: int) -> Optional[Dict[str, int]]:
    """``{casefolded name: face index}`` from the model's JSON answer (None:
    there is none); a face given to two names is nobody's."""
    content = re.sub(r"^.*</think>", "", content or "", flags=re.S | re.I)
    m = None if re.search(r"<think>", content, re.I) else re.search(r"\{.*\}", content, re.S)
    try:
        data = json.loads(m.group(0)) if m else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        return None
    said = {str(k).strip().casefold(): v for k, v in data.items()}
    picked = {}
    for name in names:
        v = said.get(name.casefold())
        if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= n:
            picked[name.casefold()] = v - 1
    taken = list(picked.values())
    return {k: v for k, v in picked.items() if taken.count(v) == 1}


def known_faces_by_name(project: dict, panel: dict, faces: Optional[Faces]) -> Optional[Dict[str, int]]:
    """faces_by_name for use under a project lock: never asks."""
    return faces_by_name(project, panel, faces)
