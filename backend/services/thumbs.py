"""Grid thumbnails: a WebP of an image at a fixed width, made once.

``GET /api/assets/file/{id}?w=256`` and ``/api/archive/images/{id}/serve?w=256``
serve ``DATA_DIR/assets/thumbs/<key>_<w>.webp`` instead of the full PNG (a
1024x1536 panel is ~1.3 MB; its 256 px WebP a few KB). Never upscaled (a
source narrower than ``w`` is re-encoded at its own size), alpha kept. The
orphan-asset cleanup leaves this folder to ``prune_thumbs``. Callers pass the
folder (``thumbs_dir_for``), so a relocated asset store keeps its own.
"""
import logging
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Dict, Iterable, Optional

from fastapi import HTTPException


logger = logging.getLogger(__name__)

THUMB_WIDTHS = (128, 256, 512)
_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,160}$")

# one lock per thumb file: two grid requests for the same thumb encode it once
_locks: Dict[str, threading.Lock] = {}
_locks_guard = threading.Lock()


def check_width(w: Optional[int]) -> Optional[int]:
    """The ``?w=`` query: None (full image) or one of THUMB_WIDTHS, else 400."""
    if w is None:
        return None
    if w not in THUMB_WIDTHS:
        raise HTTPException(status_code=400,
                            detail=f"w must be one of {', '.join(map(str, THUMB_WIDTHS))}")
    return w


def thumbs_dir_for(assets_dir: Path) -> Path:
    """The thumbs folder of an assets folder (DATA_DIR/assets/thumbs)."""
    return Path(assets_dir) / "thumbs"


def thumb_path(thumbs_dir: Path, key: str, w: int) -> Path:
    return thumbs_dir / f"{key}_{w}.webp"


def _lock_for(name: str) -> threading.Lock:
    with _locks_guard:
        lk = _locks.get(name)
        if lk is None:
            lk = _locks[name] = threading.Lock()
        return lk


def get_thumb(source: Path, key: str, w: int, thumbs_dir: Path) -> Optional[Path]:
    """The thumb of ``source`` at width ``w`` (made on first use; remade when
    the source is newer). None when the source can't be decoded: the caller
    serves the original then. Blocking (PIL): call it in a thread."""
    if not _KEY_RE.fullmatch(key):
        return None
    out = thumb_path(thumbs_dir, key, w)
    with _lock_for(str(out)):
        try:
            if out.stat().st_mtime_ns >= source.stat().st_mtime_ns:
                return out
        except FileNotFoundError:
            pass
        try:
            from PIL import Image, ImageOps
            with Image.open(source) as im:
                im = ImageOps.exif_transpose(im)
                has_alpha = im.mode in ("RGBA", "LA", "PA") or \
                    (im.mode == "P" and "transparency" in im.info)
                im = im.convert("RGBA" if has_alpha else "RGB")
                if im.width > w:      # never upscale
                    h = max(1, round(im.height * w / im.width))
                    im = im.resize((w, h), Image.Resampling.LANCZOS)
                thumbs_dir.mkdir(parents=True, exist_ok=True)
                fd, tmp = tempfile.mkstemp(dir=thumbs_dir, prefix=".", suffix=".part")
                try:
                    with os.fdopen(fd, "wb") as f:
                        im.save(f, "WEBP", quality=82, method=4)
                    os.replace(tmp, out)
                except BaseException:
                    Path(tmp).unlink(missing_ok=True)
                    raise
        except Exception as e:
            logger.warning("thumbnail of %s failed: %s", source, e)
            return None
    return out


def remove_thumbs(key: str, thumbs_dir: Path) -> None:
    for w in THUMB_WIDTHS:
        thumb_path(thumbs_dir, key, w).unlink(missing_ok=True)


def prune_thumbs(asset_ids: Iterable[str], thumbs_dir: Path) -> int:
    """Delete asset thumbs whose asset is gone (archive thumbs, ``archive-*``,
    are removed with their image). Returns the number removed."""
    if not thumbs_dir.is_dir():
        return 0
    keep = set(asset_ids)
    removed = 0
    for f in thumbs_dir.iterdir():
        name = f.name
        if not f.is_file() or name.startswith("archive-"):
            continue
        key = name.rsplit("_", 1)[0] if name.endswith(".webp") else None
        # stale .part files from a crash, and thumbs of removed assets
        if key is None or key not in keep:
            try:
                f.unlink()
                removed += 1
            except OSError:
                pass
    return removed
