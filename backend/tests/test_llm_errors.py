"""LLM failures come back as messages a person can act on (the storyboard used
to answer a bare "LLM: " for a timeout and "LLM: 'choices'" for an LM Studio
error body sent with HTTP 200), requests wait 15 min (a local model queues one
request at a time), and the storyboard asks once more after an odd reply.

Run: python -m pytest backend/tests/test_llm_errors.py -q
"""
import asyncio
import json
import logging
import sys
from pathlib import Path

import httpx
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.core import config, openai_client  # noqa: E402
from backend.core.openai_client import LLMBadReply, LLMTimeout, OpenAIClient  # noqa: E402

URL = "http://127.0.0.1:1234/v1"
GOOD = {"choices": [{"message": {"content": '{"panels": [{"scene": "a cafe in the snow"}]}'}}]}


@pytest.fixture
def llm(monkeypatch):
    """A client whose HTTP answers come from `replies` (callables or responses), in order."""
    monkeypatch.setattr(config.settings.api, "endpoint", URL)
    monkeypatch.setattr(config.settings.api, "api_key", "")
    monkeypatch.setattr(config.settings.api, "model", "m")
    state = {"replies": [], "timeouts": []}

    async def handler(request: httpx.Request) -> httpx.Response:
        r = state["replies"].pop(0)
        return r(request) if callable(r) else r

    real = httpx.AsyncClient

    def make(**kw):
        state["timeouts"].append(kw.get("timeout"))
        return real(transport=httpx.MockTransport(handler), **{k: v for k, v in kw.items() if k != "http2"})
    monkeypatch.setattr(openai_client.httpx, "AsyncClient", make)
    return state


def chat():
    return asyncio.run(OpenAIClient.for_request().chat_completion([{"role": "user", "content": "hi"}]))


def test_waits_fifteen_minutes(llm):
    llm["replies"] = [httpx.Response(200, json=GOOD)]
    chat()
    assert llm["timeouts"] == [900.0]


def test_error_body_with_status_200(llm):
    llm["replies"] = [httpx.Response(200, json={"error": "Model unloaded."})]
    with pytest.raises(LLMBadReply, match="Model unloaded"):
        chat()


def test_reply_that_is_not_json(llm):
    llm["replies"] = [httpx.Response(200, text="<html>proxy login</html>")]
    with pytest.raises(LLMBadReply, match="not an OpenAI-compatible reply"):
        chat()


def test_timeout_says_so(llm):
    def slow(req):
        raise httpx.ReadTimeout("", request=req)
    llm["replies"] = [slow]
    with pytest.raises(LLMTimeout) as e:
        chat()
    assert "timed out" in str(e.value) and "15 min" in str(e.value) and URL in str(e.value)


def test_unreachable_names_the_address(llm):
    def refused(req):
        raise httpx.ConnectError("", request=req)
    llm["replies"] = [refused]
    with pytest.raises(Exception, match=r"could not reach http://127\.0\.0\.1:1234/v1/chat/completions"):
        chat()


def board(text="Jade waves at Maya."):
    return asyncio.run(OpenAIClient.for_request().generate_storyboard(text, 3))


def test_storyboard_asks_again_after_an_odd_reply(llm):
    llm["replies"] = [httpx.Response(200, json={"error": "Model is loading"}), httpx.Response(200, json=GOOD)]
    assert board() == {"panels": [{"scene": "a cafe in the snow", "characters": [], "dialogue": ""}]}


def test_storyboard_error_is_readable_and_logged(llm, caplog):
    def slow(req):
        raise httpx.ReadTimeout("", request=req)
    llm["replies"] = [slow]
    with caplog.at_level(logging.WARNING, logger="backend.core.openai_client"):
        res = board()
    assert res["panels"] == [] and "timed out" in res["error"]
    assert any("storyboard failed" in r.getMessage() and "timed out" in r.getMessage() for r in caplog.records)


def test_agent_storyboard_502_carries_the_reason(llm, monkeypatch):
    from fastapi import HTTPException
    from backend.api.agent import projects
    monkeypatch.setattr(projects, "load_or_404", lambda pid: {"id": pid, "panels": []})
    llm["replies"] = [httpx.Response(200, json={"error": "Model unloaded."})] * 2
    with pytest.raises(HTTPException) as e:
        asyncio.run(projects.agent_storyboard(projects.StoryboardRequest(project_id="p1", text="Jade waves.")))
    assert e.value.status_code == 502 and "Model unloaded" in e.value.detail
