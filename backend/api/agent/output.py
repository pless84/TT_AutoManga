"""Agent API: page preview, local upscale and project export."""
import asyncio
import base64
import hashlib
import io
import json
import logging
import threading
import time
from collections import OrderedDict
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from PIL import Image
from pydantic import BaseModel

from ...render import render_page
from ...render.export_service import export_pages
from ...render.resolve import ref_stamp
from ...services.generation import ref_to_dataurl
from ..export_options import ExportOptionsMixin
from ._common import assets, exports_dir, find_page, load_or_404, resolve

logger = logging.getLogger(__name__)

router = APIRouter()


# ---------------------------------------------------------------------------
# Preview & export
# ---------------------------------------------------------------------------

PREVIEW_FORMATS = {"png": "image/png", "jpeg": "image/jpeg"}
PREVIEW_CACHE_BYTES = 64 * 1024 * 1024   # rendered previews kept in memory


class _PreviewCache:
    """Rendered preview bytes by key, most recently used first, up to
    PREVIEW_CACHE_BYTES. The key covers the page JSON, the render options
    and the stamp of every file the page draws, so an edit (or a replaced
    image) is a new key."""

    def __init__(self, max_bytes: int):
        self.max_bytes = max_bytes
        self._cache: "OrderedDict[str, bytes]" = OrderedDict()
        self._used = 0
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[bytes]:
        with self._lock:
            data = self._cache.get(key)
            if data is not None:
                self._cache.move_to_end(key)
            return data

    def put(self, key: str, data: bytes) -> None:
        if len(data) > self.max_bytes // 4:
            return
        with self._lock:
            if key in self._cache:
                return
            self._cache[key] = data
            self._used += len(data)
            while self._used > self.max_bytes:
                _, old = self._cache.popitem(last=False)
                self._used -= len(old)

    def clear(self) -> None:
        with self._lock:
            self._cache.clear()
            self._used = 0


preview_cache = _PreviewCache(PREVIEW_CACHE_BYTES)


def _fonts_stamp() -> list:
    """Names, mtimes and sizes of the lettering fonts in data/fonts: a font
    added or replaced changes how the text renders, so it is a new key."""
    from ...render import fonts
    try:
        return sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size)
                      for p in fonts._USER_FONT_DIR.iterdir() if p.is_file())
    except OSError:
        return []


def _preview_key(page: Dict[str, Any], scale: float, fmt: str, quality: int) -> str:
    stamps = sorted({json.dumps(ref_stamp(el.get(k), assets()))
                     for el in page.get("elements", []) if isinstance(el, dict)
                     for k in ("src", "originalSrc") if isinstance(el.get(k), str)})
    blob = json.dumps([page, scale, fmt, quality, stamps, _fonts_stamp()], sort_keys=True,
                      separators=(",", ":"), default=str)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()


@router.get("/projects/{project_id}/pages/{page_id}/preview.png")
async def page_preview(request: Request, project_id: str, page_id: str,
                       scale: float = 2.0, format: str = "png",
                       quality: int = 90, v: Optional[str] = None):
    """One page rendered server-side. ``format=jpeg`` (``quality`` 1-100,
    default 90) is ~100x faster to encode and ~4x smaller than PNG: use it
    to show pages; PNG (fast compression) keeps every pixel for agents.
    ``v`` (any value, e.g. the project's updatedAt) lets the browser keep
    the response for a day without asking (a page edit is a new ``v``; a
    new font is not, hence not longer). Without it the browser revalidates
    with the ETag."""
    fmt = format.lower()
    if fmt == "jpg":
        fmt = "jpeg"
    if fmt not in PREVIEW_FORMATS:
        raise HTTPException(status_code=400, detail="format must be png or jpeg")
    quality = min(100, max(1, quality))
    project = await asyncio.to_thread(load_or_404, project_id)
    page = find_page(project, page_id)
    scale = min(8.0, max(0.5, scale))
    key = await asyncio.to_thread(_preview_key, page, scale, fmt, quality)
    etag = f'"{key}"'
    headers = {"ETag": etag,
               "Cache-Control": "private, max-age=86400" if v
               else "private, no-cache"}
    if etag in request.headers.get("if-none-match", ""):
        return Response(status_code=304, headers=headers)
    data = preview_cache.get(key)
    if data is None:
        # CPU-bound PIL work: keep the event loop (and every other request) free
        data = await asyncio.to_thread(_render_preview, page, scale, fmt, quality)
        preview_cache.put(key, data)
    return Response(content=data, media_type=PREVIEW_FORMATS[fmt], headers=headers)


def _render_preview(page: Dict[str, Any], scale: float, fmt: str = "png",
                    quality: int = 90) -> bytes:
    img = render_page(page, scale, resolve)
    buf = io.BytesIO()
    if fmt == "jpeg":
        img.convert("RGB").save(buf, format="JPEG", quality=quality)
    else:
        # a preview is looked at, not archived: zlib level 1 encodes ~3.5x
        # faster than the default 6 for ~10% more bytes
        img.save(buf, format="PNG", compress_level=1)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Local upscale (optional onnxruntime; no SwarmUI needed)
# ---------------------------------------------------------------------------

class UpscaleRequest(BaseModel):
    asset_url: str                     # /api/assets/file/... or data: URL
    model: str = "realesrgan-anime-6b"
    tile: int = 512                    # tile edge in px; memory/speed knob


@router.get("/inference-models")
async def list_inference_models():
    """Local ONNX upscale models + whether onnxruntime is installed."""
    from ...inference import INFERENCE_MODELS, available
    return {"available": available(),
            "models": [{"id": mid, "scale": m["scale"],
                        "description": m["description"]}
                       for mid, m in INFERENCE_MODELS.items()]}


@router.post("/upscale")
async def upscale_asset(req: UpscaleRequest):
    """Upscale an existing asset with a local ONNX model (x4) and register
    the result as a new asset (kind="upscale")."""
    from ...inference import InferenceUnavailable, ModelError, upscale_bytes
    src = await asyncio.to_thread(ref_to_dataurl, req.asset_url)
    if not src:
        raise HTTPException(status_code=400,
                            detail="asset_url must be an asset URL or data: URL")
    try:
        raw = base64.b64decode(src.split(",", 1)[1])
        out = await asyncio.to_thread(upscale_bytes, raw, req.model, req.tile)
    except InferenceUnavailable as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ModelError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except httpx.HTTPError as e:   # model download transport failure
        raise HTTPException(status_code=502, detail=f"model download failed: {e}")
    except (ValueError, OSError) as e:   # UnidentifiedImageError is an OSError
        raise HTTPException(status_code=400, detail=f"invalid image: {e}")

    img = Image.open(io.BytesIO(out))
    from ...inference import INFERENCE_MODELS
    factor = INFERENCE_MODELS[req.model]["scale"]
    entry = await asyncio.to_thread(
        assets().save_bytes, out, ext="png", kind="upscale",
        meta={"source_asset": req.asset_url, "model": req.model,
              "scale": factor, "width": img.size[0], "height": img.size[1]})
    logger.info("agent/upscale model=%s %dx%d -> %dx%d", req.model,
                img.size[0] // factor, img.size[1] // factor,
                img.size[0], img.size[1])
    return {"asset_id": entry["asset_id"],
            "url": assets().url_for(entry["asset_id"]),
            "width": img.size[0], "height": img.size[1],
            "model": req.model}


class AgentExportRequest(ExportOptionsMixin):
    project_id: str
    format: str = "both"       # pdf | zip | both
    scale: float = 2.0
    page_numbers: bool = False # stamp page numbers (cover stays unnumbered)


@router.post("/export")
async def agent_export(req: AgentExportRequest):
    project = await asyncio.to_thread(load_or_404, req.project_id)
    pages = project.get("composerPages") or []
    if not pages:
        raise HTTPException(status_code=400,
                            detail="project has no composer pages; build pages first")
    if req.format not in ("pdf", "zip", "both"):
        raise HTTPException(status_code=400, detail="format must be pdf|zip|both")
    fmt = req.format
    opts = req.export_options()
    base_name = f"manga_{req.project_id[:8]}_{time.strftime('%Y%m%d_%H%M%S')}"
    # minutes of PIL/reportlab work for a long project: run it in a thread
    result = await asyncio.to_thread(
        export_pages, pages, fmt, min(8.0, max(0.5, req.scale)),
        resolve, exports_dir(), base_name,
        page_numbers=req.page_numbers, opts=opts)
    logger.info("agent/export project=%s fmt=%s base=%s", req.project_id, fmt,
                base_name)
    return result
