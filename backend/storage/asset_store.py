"""File-based asset storage.

Images used to be embedded in project.json as base64 data URLs, which made
projects grow unbounded. Assets now live as flat files under ``data/assets/``
with metadata in ``data/assets/index.json``; projects reference them via
``/api/assets/file/<asset_id>`` URLs. ``StorageManager.save_project``
normalizes legacy data URLs on save (see manager.py).
"""
import base64
import json
import logging
import shutil
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from ..core.config import atomic_write_json

_EXT_BY_MIME = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


class AssetStore:
    def __init__(self, root: Path, index_file: Path):
        self.root = root
        self.index_file = index_file
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._index: Dict[str, Dict[str, Any]] = self._load()
        self._local = threading.local()   # per thread: batch depth, unflushed changes

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if self.index_file.exists():
            try:
                with open(self.index_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception as e:
                logging.warning("asset index unreadable (%s); backed up and "
                                "starting empty", e)
                try:
                    shutil.copy2(self.index_file,
                                 self.index_file.with_name(self.index_file.name + ".corrupt"))
                except OSError:
                    pass
        return {}

    def _flush(self) -> None:
        """Write index.json (caller holds _lock); inside batch(), only note
        that it must be written. Compact: it grows with every asset and is
        rewritten whole."""
        if getattr(self._local, "depth", 0):
            self._local.dirty = True
            return
        atomic_write_json(self.index_file, self._index,
                          ensure_ascii=False, separators=(",", ":"))

    @contextmanager
    def batch(self):
        """Within this block (on this thread) index changes are written once,
        when it ends, instead of once per asset; also when the block raises,
        since the asset files are already on disk. Nests."""
        depth = getattr(self._local, "depth", 0)
        self._local.depth = depth + 1
        try:
            yield self
        finally:
            self._local.depth = depth
            if depth == 0 and getattr(self._local, "dirty", False):
                self._local.dirty = False
                with self._lock:
                    self._flush()

    def save_bytes(self, data: bytes, ext: str = "png", *,
                   project_id: Optional[str] = None, kind: str = "embed",
                   meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        asset_id = uuid.uuid4().hex
        ext = (ext or "png").lstrip(".").lower()
        if ext not in ("png", "jpg", "jpeg", "webp"):
            ext = "png"
        path = self.root / f"{asset_id}.{ext}"
        path.write_bytes(data)
        entry = {
            "asset_id": asset_id,
            "path": str(path),
            "project_id": project_id,
            "kind": kind,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            **(meta or {}),
        }
        with self._lock:
            self._index[asset_id] = entry
            self._flush()
        return entry

    def save_dataurl(self, dataurl: str, **kwargs) -> Dict[str, Any]:
        header, _, b64 = dataurl.partition(",")
        mime = header[5:].split(";")[0] if header.startswith("data:") else "image/png"
        ext = _EXT_BY_MIME.get(mime, "png")
        return self.save_bytes(base64.b64decode(b64), ext=ext, **kwargs)

    def get(self, asset_id: str) -> Optional[Dict[str, Any]]:
        return self._index.get(asset_id)

    def url_for(self, asset_id: str) -> str:
        return f"/api/assets/file/{asset_id}"

    def path_for(self, asset_id: str) -> Optional[Path]:
        entry = self._index.get(asset_id)
        if entry and Path(entry["path"]).exists():
            return Path(entry["path"])
        return None

    def open_image(self, asset_id: str):
        p = self.path_for(asset_id)
        if p is None:
            return None
        try:
            from PIL import Image
            return Image.open(p)
        except Exception:
            return None

    def ids(self):
        return set(self._index.keys())

    def remove(self, asset_id: str) -> bool:
        with self._lock:
            entry = self._index.pop(asset_id, None)
            self._flush()
        if entry:
            Path(entry["path"]).unlink(missing_ok=True)
            return True
        return False

    def remove_many(self, asset_ids: Iterable[str]) -> int:
        """Remove several assets with a single index flush; returns count."""
        with self._lock:
            entries = [self._index.pop(a, None) for a in asset_ids]
            entries = [e for e in entries if e]
            if entries:
                self._flush()
        for entry in entries:
            Path(entry["path"]).unlink(missing_ok=True)
        return len(entries)


from ..core.config import DATA_DIR  # noqa: E402

asset_store = AssetStore(DATA_DIR / "assets", DATA_DIR / "assets" / "index.json")
