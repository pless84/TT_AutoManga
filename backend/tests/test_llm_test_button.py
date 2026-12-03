"""POST /api/settings/test-llm (Settings → API "Test"): one tiny chat request
with the form's endpoint/key/model, saved or not; the stored key only goes to
the stored endpoint; failures come back as {ok: false, error, hint}, never a 5xx.

Run: python -m pytest backend/tests/test_llm_test_button.py -q
"""
import asyncio
import json
import sys
from pathlib import Path

import httpx
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.core import config, openai_client  # noqa: E402
from backend.api import settings as settings_api  # noqa: E402

STORED = "https://stored.example/v1"
OTHER = "https://other.example/v1"


def _mock(monkeypatch, respond):
    monkeypatch.setattr(config.settings.api, "endpoint", STORED)
    monkeypatch.setattr(config.settings.api, "api_key", "sk-STORED")
    monkeypatch.setattr(config.settings.api, "model", "stored-model")
    sent = []

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        sent.append({"url": str(request.url), "auth": request.headers.get("authorization"),
                     "model": body.get("model"), "max_tokens": body.get("max_tokens")})
        return respond(request)

    real = httpx.AsyncClient
    monkeypatch.setattr(openai_client.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler),
                                          **{k: v for k, v in kw.items() if k != "http2"}))
    return sent


def _ok(_req):
    return httpx.Response(200, json={"model": "served-model",
                                     "choices": [{"message": {"content": "OK"}}]})


def run(body):
    return asyncio.run(settings_api.test_llm(settings_api.LLMTestRequest(**body)))


def test_ok_with_the_stored_settings(monkeypatch):
    sent = _mock(monkeypatch, _ok)
    res = run({})
    assert res["ok"] is True and res["model"] == "served-model" and res["reply"] == "OK"
    assert isinstance(res["durationMs"], int)
    assert sent == [{"url": f"{STORED}/chat/completions", "auth": "Bearer sk-STORED",
                     "model": "stored-model", "max_tokens": 16}]


def test_unsaved_form_values_are_used(monkeypatch):
    sent = _mock(monkeypatch, _ok)
    run({"endpoint": OTHER + "/", "api_key": "sk-NEW", "model": "new-model"})
    assert sent[0]["url"] == f"{OTHER}/chat/completions"
    assert sent[0]["auth"] == "Bearer sk-NEW" and sent[0]["model"] == "new-model"


def test_stored_key_never_goes_to_another_endpoint(monkeypatch):
    sent = _mock(monkeypatch, _ok)
    run({"endpoint": OTHER, "api_key": "****ORED"})   # the masked echo of the stored key
    assert sent[0]["url"].startswith(OTHER) and sent[0]["auth"] is None


def test_rejected_key_says_so(monkeypatch):
    _mock(monkeypatch, lambda r: httpx.Response(401, json={"error": {"message": "Incorrect API key"}}))
    res = run({})
    assert res["ok"] is False and res["status"] == 401
    assert "Incorrect API key" in res["error"] and "key" in res["hint"].lower()


def test_wrong_path_hints_at_v1(monkeypatch):
    _mock(monkeypatch, lambda r: httpx.Response(404, text="Not Found"))
    res = run({"endpoint": "http://127.0.0.1:1234"})
    assert res["ok"] is False and "/v1" in res["hint"]


def test_unreachable_endpoint(monkeypatch):
    def boom(req):
        raise httpx.ConnectError("Connection refused", request=req)
    _mock(monkeypatch, boom)
    res = run({})
    assert res["ok"] is False and res["status"] is None
    assert "Connection refused" in res["error"] and "running" in res["hint"]


def test_no_endpoint(monkeypatch):
    _mock(monkeypatch, _ok)
    monkeypatch.setattr(config.settings.api, "endpoint", "")
    res = run({})
    assert res["ok"] is False and "endpoint" in res["error"].lower()


def test_reply_without_choices(monkeypatch):
    _mock(monkeypatch, lambda r: httpx.Response(200, text="<html>login</html>"))
    res = run({})
    assert res["ok"] is False and "not an OpenAI" in res["error"]
