"""A SwarmUI generation may wait in SwarmUI's queue: it gets 15 minutes, and
running out says so (an httpx timeout's own message is empty)."""
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import httpx

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.core import swarmui_client as sc  # noqa: E402


class _Client:
    def __init__(self):
        self.timeouts = []

    async def post(self, url, json=None, timeout=None):
        self.timeouts.append(timeout)
        raise httpx.ReadTimeout("")


def _swarm(monkeypatch, client):
    swarm = sc.SwarmUIClient()

    async def ok(base):
        return True

    @asynccontextmanager
    async def http(base):
        yield client

    monkeypatch.setattr(swarm, "ensure_session", ok)
    monkeypatch.setattr(swarm, "_http", http)
    return swarm


def test_a_queued_generation_gets_15_minutes(monkeypatch):
    client = _Client()
    out = asyncio.run(_swarm(monkeypatch, client).generate_image("a cat"))
    assert client.timeouts == [900.0]
    assert out["success"] is False
    assert out["error"].startswith("no answer from SwarmUI within 15 min")


def test_an_error_without_text_names_its_type(monkeypatch):
    class Boom(_Client):
        async def post(self, url, json=None, timeout=None):
            raise RuntimeError()

    out = asyncio.run(_swarm(monkeypatch, Boom()).generate_image("a cat"))
    assert out == {"success": False, "error": "RuntimeError"}
