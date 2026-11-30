"""What the face detector and the vision model said about a picture, kept
through restarts (``data/recognition.db``, SQLite).

A cache only: every answer can be worked out again, so deleting the file is
always safe, and nothing here raises. Rows hold a hash of what was asked and
the answer; the names of characters recognised are in it, their descriptions,
the model's address and its key are not.
"""
import hashlib
import json
import logging
import sqlite3
import threading
import time
from contextlib import closing
from typing import Any, Optional

from .core.config import DATA_DIR

logger = logging.getLogger(__name__)

PATH = DATA_DIR / "recognition.db"
MAX_ROWS = 50_000           # about 20 MB; the oldest answers go first
MAX_BYTES = 20_000          # a longer answer is not kept
PRUNE_EVERY = 500           # answers stored between prunings
WAIT = 0.5                  # seconds for another writer
RETRY_AFTER = 60.0          # seconds without the file after it failed

_lock = threading.Lock()
_failed_at: Optional[float] = None
_stored = 0


def _hash(kind: str, asked: Any) -> str:
    return hashlib.sha256(json.dumps([kind, asked], sort_keys=True).encode("utf-8", "surrogatepass")).hexdigest()


def _open() -> sqlite3.Connection:
    db = sqlite3.connect(PATH, timeout=WAIT, isolation_level=None)
    try:
        db.execute("CREATE TABLE IF NOT EXISTS answers (key TEXT PRIMARY KEY, answer TEXT NOT NULL, at REAL NOT NULL)")
    except BaseException:
        db.close()
        raise
    return db


def _broke(error: Exception) -> None:
    """Carry on without the file for a while; a damaged one is started anew."""
    global _failed_at
    _failed_at = time.monotonic()
    logger.warning("recognition answers not kept: %s", error)
    if isinstance(error, sqlite3.DatabaseError) and not isinstance(error, sqlite3.OperationalError):
        try:
            PATH.unlink(missing_ok=True)
            _failed_at = None
        except OSError:
            pass


def _usable() -> bool:
    return _failed_at is None or time.monotonic() - _failed_at >= RETRY_AFTER


def get(kind: str, asked: Any) -> Any:
    """The stored answer, or None."""
    try:
        if not _usable() or not PATH.exists():
            return None
        key = _hash(kind, asked)
        with closing(_open()) as db:
            row = db.execute("SELECT answer FROM answers WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None
    except sqlite3.Error as e:
        _broke(e)
    except Exception as e:
        logger.debug("recognition answer not read: %s", e)
    return None


def put(kind: str, asked: Any, answer: Any) -> None:
    global _stored
    try:
        if not _usable():
            return
        text = json.dumps(answer)
        if len(text) > MAX_BYTES:
            return
        key = _hash(kind, asked)
        with _lock, closing(_open()) as db:
            db.execute("INSERT OR REPLACE INTO answers VALUES (?, ?, ?)", (key, text, time.time()))
            _stored += 1
            if _stored % PRUNE_EVERY == 1:
                db.execute("DELETE FROM answers WHERE key IN "
                           "(SELECT key FROM answers ORDER BY at DESC LIMIT -1 OFFSET ?)", (MAX_ROWS,))
    except sqlite3.Error as e:
        _broke(e)
    except Exception as e:
        logger.debug("recognition answer not stored: %s", e)
