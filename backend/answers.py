"""What the face detector and the vision model said about a picture, kept
through restarts (``data/recognition.db``, SQLite).

A cache only: every answer can be worked out again, so deleting the file is
always safe, and nothing here raises. Each answer carries a checksum, and a
file found damaged is deleted and started anew. Rows hold a hash of what was
asked and the answer; the names of characters recognised are in it, their descriptions,
the model's address and its key are not.
"""
import hashlib
import json
import logging
import os
import sqlite3
import threading
import time
from contextlib import closing
from typing import Any, Optional, Tuple

from .core.config import DATA_DIR

logger = logging.getLogger(__name__)

PATH = DATA_DIR / "recognition.db"
MAX_ROWS = 50_000           # about 20 MB; the oldest answers go first
MAX_BYTES = 20_000          # a longer answer is not kept
PRUNE_EVERY = 500           # answers stored between prunings
WAIT = 0.5                  # seconds for another writer
RETRY_AFTER = 60.0          # seconds without the file after it failed
# Errors that say nothing about the file's content (by message: error codes
# need Python 3.11). Any other is taken as damage.
NOT_DAMAGE = ("locked", "locking protocol", "unable to open", "disk i/o error", "disk is full", "out of memory",
              "readonly", "permission denied", "not authorized", "interrupted")

_lock = threading.Lock()
_failed_at: Optional[float] = None
_stored = 0


class _Damaged(Exception):
    """The file holds something that was never stored."""


# (UnicodeError: sqlite3 failing to put its message about damaged text together)
_FILE_ERRORS = (sqlite3.Error, _Damaged, UnicodeError)


def _hash(kind: str, asked: Any) -> str:
    return hashlib.sha256(json.dumps([kind, asked], sort_keys=True).encode("utf-8", "surrogatepass")).hexdigest()


def _sealed(key: str, text: str) -> bytes:
    """The answer as it is stored: after a checksum of itself and its key."""
    return (hashlib.sha256((key + text).encode()).hexdigest()[:16] + text).encode()


def _row(db: sqlite3.Connection, key: str) -> Optional[bytes]:
    row = db.execute("SELECT answer FROM answers WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def _open() -> sqlite3.Connection:
    db = sqlite3.connect(PATH, timeout=WAIT, isolation_level=None)
    try:
        db.text_factory = bytes         # damaged text needn't be UTF-8
        db.execute("CREATE TABLE IF NOT EXISTS answers (key TEXT PRIMARY KEY, answer TEXT NOT NULL, at REAL NOT NULL)")
    except BaseException:
        db.close()
        raise
    return db


def _file() -> Optional[Tuple[int, int]]:
    """Which file is at PATH."""
    try:
        st = os.stat(PATH)
        return st.st_dev, st.st_ino
    except OSError:
        return None


def _is_damage(error: Exception) -> bool:
    if isinstance(error, (_Damaged, UnicodeError)):
        return True
    if not isinstance(error, sqlite3.DatabaseError):
        return False
    text = str(error).lower()
    if "readonly" in text:      # a damaged header can say so too
        return os.access(PATH, os.W_OK) and os.access(PATH.parent, os.W_OK)
    return not any(part in text for part in NOT_DAMAGE)


def _broke(error: Exception, file: Optional[Tuple[int, int]]) -> bool:
    """Start a damaged ``file`` anew (True), or carry on without it for a while."""
    global _failed_at
    if _is_damage(error):
        try:
            with _lock:
                if _file() == file:     # else it was already started anew
                    logger.warning("recognition answers damaged, started anew: %s", error)
                    # journals first: one left behind would be played into the new file
                    for end in ("-journal", "-wal", "-shm", ""):
                        PATH.with_name(PATH.name + end).unlink(missing_ok=True)
                _failed_at = None
            return True
        except OSError as e:
            error = e
    _failed_at = time.monotonic()
    logger.warning("recognition answers not kept: %s", error)
    return False


def _usable() -> bool:
    return _failed_at is None or time.monotonic() - _failed_at >= RETRY_AFTER


def get(kind: str, asked: Any) -> Any:
    """The stored answer, or None."""
    try:
        if not _usable() or not PATH.exists():
            return None
        key, file = _hash(kind, asked), _file()
        try:
            with closing(_open()) as db:
                stored = _row(db, key)
            if stored is None:
                return None
            text = stored[16:].decode("utf-8", "replace") if isinstance(stored, bytes) else ""
            if stored != _sealed(key, text):
                raise _Damaged("an answer's checksum is wrong")
            return json.loads(text)
        except _FILE_ERRORS as e:
            _broke(e, file)
    except Exception as e:
        logger.debug("recognition answer not read: %s", e)
    return None


def put(kind: str, asked: Any, answer: Any) -> None:
    try:
        if not _usable():
            return
        text = json.dumps(answer)
        if len(text) > MAX_BYTES:
            return
        key = _hash(kind, asked)
        for _ in range(2):              # again in a new file, when this one is damaged
            file = _file()
            try:
                with _lock, closing(_open()) as db:
                    _store(db, key, _sealed(key, text))
                return
            except _FILE_ERRORS as e:
                if not _broke(e, file):
                    return
    except Exception as e:
        logger.debug("recognition answer not stored: %s", e)


def _store(db: sqlite3.Connection, key: str, sealed: bytes) -> None:
    global _stored
    db.execute("INSERT OR REPLACE INTO answers VALUES (?, ?, ?)", (key, sealed.decode(), time.time()))
    if _row(db, key) != sealed:
        raise _Damaged("an answer just stored isn't there")
    _stored += 1
    if _stored % PRUNE_EVERY == 1:
        db.execute("DELETE FROM answers WHERE key IN "
                   "(SELECT key FROM answers ORDER BY at DESC LIMIT -1 OFFSET ?)", (MAX_ROWS,))
