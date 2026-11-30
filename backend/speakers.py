"""Which face in a panel's picture belongs to which character, so balloon
tails can point at their speaker.

A panel with one character and one (clearly largest) face needs no help.
Otherwise a vision model is asked, if one is configured
(``settings.api.visionModel``, on the same OpenAI-compatible endpoint as the
text model; empty = never): it sees the picture with its faces numbered, and
the characters' descriptions. Answers are cached per picture. Nothing here
raises: unknown people are None, and tails then stay as they were.
"""
import base64
import io
import json
import logging
import re
import threading
import time
from collections import OrderedDict
from typing import Dict, List, Optional, Tuple

import httpx

from .core.config import settings
from .faces import Faces
from .prompting import resolve_blocks

logger = logging.getLogger(__name__)

SIDE = 768              # longest side of the picture sent
MAX_PEOPLE = 6
MAX_DESCRIPTION = 300
MAX_TOKENS = 1500       # room for a thinking model; the answer itself is tiny
MAX_CACHED = 4096
MAX_WARM_SECONDS = 90   # one request's questions; later pictures keep plain tails
TIMEOUT = 60.0          # one question (the first one may load the model)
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
                  ask: bool = False) -> Optional[Dict[str, int]]:
    """``{casefolded name: index in faces.boxes}`` of the recognised
    characters, or None when nobody is known. A name missing from a dict was
    looked for and not found. ``ask=False`` only uses earlier answers."""
    try:
        names = characters(panel)
        if not faces or not faces.boxes or not names:
            return None
        if len(names) == 1:
            order = sorted(range(len(faces.boxes)), key=lambda i: -_area(faces.boxes[i]))
            if len(order) == 1 or _area(faces.boxes[order[0]]) >= MAIN_FACE * _area(faces.boxes[order[1]]):
                return {names[0].casefold(): order[0]}
        return _recognised(project, panel, faces, names, ask)
    except Exception as e:
        logger.warning("characters not recognised: %s", e)
        return None


def _recognised(project, panel, faces, names, ask) -> Optional[Dict[str, int]]:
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
    key = (settings.api.endpoint, model, stamp, tuple(faces.boxes), people)
    found = _cached(key)
    if found is None and ask:
        with _ask_lock:
            found = _cached(key)
            if found is None and not _resting():
                found = _ask(model, panel["image"], faces, people)
                if found is not None:
                    with _lock:
                        _cache[key] = found
                        while len(_cache) > MAX_CACHED:
                            _cache.popitem(last=False)
    return found or None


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


def _ask(model: str, src: str, faces: Faces, people: Tuple[Tuple[str, str], ...]) -> Optional[Dict[str, int]]:
    """The vision model's answer ({} = nobody, or not readable); None when it
    can't be asked (not cached: asked again after RETRY_AFTER)."""
    global _failed_at
    picture = _numbered(src, faces)
    if picture is None:
        return {}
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
    headers = {"Authorization": f"Bearer {settings.api.api_key}"} if settings.api.api_key else {}
    url = f"{settings.api.endpoint.rstrip('/')}/chat/completions"
    try:
        with httpx.Client(timeout=TIMEOUT, trust_env=False) as http:
            r = http.post(url, json=body, headers=headers)
            if r.status_code in (400, 422):     # an endpoint without structured output
                body.pop("response_format")
                r = http.post(url, json=body, headers=headers)
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"] or ""
    except Exception as e:
        _failed_at = time.monotonic()
        logger.warning("vision model %s not asked: %s", model, e)
        return None
    _failed_at = None
    return parse(content, names, n)


def parse(content: str, names: List[str], n: int) -> Dict[str, int]:
    """``{casefolded name: face index}`` from the model's JSON answer; a face
    given to two names is nobody's."""
    content = re.sub(r"^.*</think>", "", content or "", flags=re.S | re.I)
    m = re.search(r"\{.*\}", content, re.S)
    try:
        data = json.loads(m.group(0)) if m else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        return {}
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
