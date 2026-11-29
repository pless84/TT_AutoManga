"""Resolve element image refs to PIL images / bytes.

Only three ref forms are accepted — data: URLs, managed assets
(``/api/assets/file/<id>``) and archive images
(``/api/archive/images/<id>/serve``, resolved through the archive's own
metadata). Plain filesystem paths are refused: refs come from clients, and
honouring them would let any request read (and export) arbitrary files.
"""
import base64
import io
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Callable, Optional
from PIL import Image

ASSET_PREFIX = "/api/assets/file/"
ARCHIVE_PREFIX = "/api/archive/images/"


def ref_to_path(ref: str, asset_store) -> Optional[Path]:
    """Managed file behind an asset / archive ref, or None (also for data:
    URLs and anything that looks like a filesystem path)."""
    if not isinstance(ref, str):
        return None
    if ref.startswith(ASSET_PREFIX):
        asset_id = ref[len(ASSET_PREFIX):].split("?", 1)[0]
        return asset_store.path_for(asset_id) if asset_id else None
    if ref.startswith(ARCHIVE_PREFIX):
        from ..api.archive import resolve_archive_ref
        return resolve_archive_ref(ref)
    return None


def ref_to_bytes(ref: str, asset_store) -> Optional[bytes]:
    try:
        if not isinstance(ref, str) or not ref:
            return None
        if ref.startswith("data:"):
            return base64.b64decode(ref.partition(",")[2])
        path = ref_to_path(ref, asset_store)
        return path.read_bytes() if path else None
    except Exception:
        return None


def make_resolver(asset_store) -> Callable[[str], Optional[Image.Image]]:
    def resolve(url: str) -> Optional[Image.Image]:
        try:
            if not url:
                return None
            if url.startswith("data:"):
                _, _, b64 = url.partition(",")
                return Image.open(io.BytesIO(base64.b64decode(b64)))
            if url.startswith(ASSET_PREFIX):
                return asset_store.open_image(url[len(ASSET_PREFIX):].split("?", 1)[0])
            path = ref_to_path(url, asset_store)
            if path:
                return Image.open(path)
        except Exception:
            return None
        return None
    return resolve


def ref_stamp(ref: str, asset_store):
    """(path, mtime, size) of the file behind an asset / archive ref, or None
    (data: URLs, unknown or missing files): what a cached decode or render
    of that ref is keyed on, so a replaced or deleted file is never served
    from a cache."""
    path = ref_to_path(ref, asset_store)
    if path is None:
        return None
    try:
        st = path.stat()
    except OSError:
        return None
    return str(path), st.st_mtime_ns, st.st_size


SHARED_PIXELS = 32_000_000   # decoded pixels kept between requests (~100-130 MB)


class _DecodedCache:
    """Decoded images shared by every request (previews, exports), most
    recently used first, up to ``max_pixels``. Keyed on the file's stamp.
    The renderer only reads the images (crop/convert/resize make new ones),
    so threads can share one decoded image."""

    def __init__(self, max_pixels: int):
        self.max_pixels = max_pixels
        self._cache: "OrderedDict[tuple, Image.Image]" = OrderedDict()
        self._used = 0
        self._lock = threading.Lock()

    def get(self, key):
        with self._lock:
            img = self._cache.get(key)
            if img is not None:
                self._cache.move_to_end(key)
            return img

    def put(self, key, img: Image.Image) -> None:
        px = img.width * img.height
        if px > self.max_pixels:
            return
        with self._lock:
            if key in self._cache:
                return
            self._cache[key] = img
            self._used += px
            while self._used > self.max_pixels:
                _, old = self._cache.popitem(last=False)
                self._used -= old.width * old.height

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._used = 0


decoded_cache = _DecodedCache(SHARED_PIXELS)


def cached_resolver(asset_store) -> Callable[[str], Optional[Image.Image]]:
    """make_resolver, with files decoded once and kept in ``decoded_cache``
    (data: URLs are decoded per call: they have no file to key on)."""
    base = make_resolver(asset_store)

    def resolve(url: str) -> Optional[Image.Image]:
        if not isinstance(url, str) or not url or url.startswith("data:"):
            return base(url)
        key = ref_stamp(url, asset_store)
        if key is None:
            return None
        img = decoded_cache.get(key)
        if img is not None:
            return img
        img = base(url)
        if img is None:
            return None
        try:
            img.load()
        except Exception:
            return None
        if getattr(img, "n_frames", 1) > 1:
            # PIL keeps an animated file open after load(): keep a copy of
            # the first frame (what the renderer draws) and let it go
            frame = img.copy()
            img.close()
            img = frame
        decoded_cache.put(key, img)
        return img
    return resolve


MEMO_PIXELS = 48_000_000   # decoded pixels one export keeps around (~190 MB as RGBA)


def memo_resolver(resolve: Optional[Callable[[str], Optional[Image.Image]]],
                  max_pixels: int = MEMO_PIXELS) -> Optional[Callable[[str], Optional[Image.Image]]]:
    """One export's resolver: each ref is opened and decoded once, while it is
    among the most recently used ``max_pixels`` worth of images. An export
    meets the same picture again and again (a collection cover and title
    thumbnail re-render an episode's first page, overlays and panels repeat
    across pages); the renderer only reads the images (crop/convert make new
    ones), so sharing one decoded image is safe. Misses are not remembered."""
    if resolve is None:
        return None
    cache: "OrderedDict[str, Image.Image]" = OrderedDict()
    used = 0

    def r(url: str) -> Optional[Image.Image]:
        nonlocal used
        if not isinstance(url, str) or not url:
            return resolve(url)
        img = cache.get(url)
        if img is not None:
            cache.move_to_end(url)
            return img
        img = resolve(url)
        if img is None:
            return None
        try:
            img.load()   # decode now, once (Image.open is lazy)
        except Exception:
            return None
        px = img.width * img.height
        if px > max_pixels:
            return img   # too big to keep
        cache[url] = img
        used += px
        while used > max_pixels:
            _, old = cache.popitem(last=False)
            used -= old.width * old.height
        return img

    return r
