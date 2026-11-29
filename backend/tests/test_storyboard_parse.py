"""Storyboard replies from the LLM: structured output, lenient parsing,
repair and one retry (backend/core/openai_client.py)."""
import asyncio
import json

import pytest

from backend.core import openai_client as oc


# --- parse_storyboard ------------------------------------------------------

def test_parses_object_root_and_bare_array():
    obj = '{"panels": [{"scene": "a", "characters": ["Jack"], "dialogue": ""}]}'
    arr = '[{"scene": "a", "characters": ["Jack"], "dialogue": ""}]'
    assert oc.parse_storyboard(obj)[0]["scene"] == "a"
    assert oc.parse_storyboard(arr)[0]["characters"] == ["Jack"]


def test_drops_think_blocks_and_fences():
    text = ('<think>maybe [1, 2] or {x}?</think>\n```json\n'
            '{"panels": [{"scene": "s", "characters": [], "dialogue": "hi"}]}\n```')
    assert oc.parse_storyboard(text) == [
        {"scene": "s", "characters": [], "dialogue": "hi"}]


def test_repairs_unescaped_quotes_from_dialogue():
    # what a small model writes for: “Oh, shoot! I am *so* sorry!”
    text = '''[
  {"scene": "Cafeteria, coffee spills", "characters": ["Jack", "Hellen"],
   "dialogue": "Hellen: "Oh, shoot! I am *so* sorry!""},
  {"scene": "He looks up", "characters": ["Jack"], "dialogue": "Jack: "It's fine," he said."}
]'''
    panels = oc.parse_storyboard(text)
    assert panels[0]["dialogue"] == 'Hellen: "Oh, shoot! I am *so* sorry!"'
    assert panels[1]["dialogue"] == 'Jack: "It\'s fine," he said.'


def test_repairs_trailing_commas_and_raw_newlines():
    text = '{"panels": [{"scene": "line one\nline two", "characters": ["A",], "dialogue": "",},],}'
    panels = oc.parse_storyboard(text)
    assert panels == [{"scene": "line one\nline two", "characters": ["A"], "dialogue": ""}]


def test_normalises_panel_fields():
    text = '[{"scene": "s", "characters": "Jack, Hellen"}, {"scene": "t", "dialogue": null}]'
    assert oc.parse_storyboard(text) == [
        {"scene": "s", "characters": ["Jack", "Hellen"], "dialogue": ""},
        {"scene": "t", "characters": [], "dialogue": ""}]


def test_unrepairable_raises():
    with pytest.raises(oc.StoryboardJSONError):
        oc.parse_storyboard('panels: scene one, scene two')


# --- generate_storyboard ---------------------------------------------------

def _reply(content):
    return {"choices": [{"message": {"content": content}}]}


GOOD = json.dumps({"panels": [{"scene": "s", "characters": ["Jack"], "dialogue": "hi"}]})


def _client(monkeypatch, replies):
    """A client whose chat_completion pops scripted replies (a string or an
    exception) and records each call's kwargs."""
    calls = []

    async def fake(self, messages, temperature=None, system_prompt=None,
                   response_format=None):
        calls.append({"messages": messages, "response_format": response_format})
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return _reply(r)

    monkeypatch.setattr(oc.OpenAIClient, "chat_completion", fake)
    c = oc.OpenAIClient()
    c.model = "test-model"
    return c, calls


def test_asks_for_structured_output(monkeypatch):
    c, calls = _client(monkeypatch, [GOOD])
    out = asyncio.run(c.generate_storyboard("story", 3))
    assert out == {"panels": [{"scene": "s", "characters": ["Jack"], "dialogue": "hi"}]}
    rf = calls[0]["response_format"]
    assert rf["type"] == "json_schema"
    assert rf["json_schema"]["schema"]["required"] == ["panels"]


def test_falls_back_when_response_format_is_rejected(monkeypatch):
    c, calls = _client(monkeypatch, [oc.LLMHTTPError(400, "response_format not supported"), GOOD])
    out = asyncio.run(c.generate_storyboard("story", 3))
    assert out["panels"][0]["scene"] == "s"
    assert calls[1]["response_format"] is None


def test_retries_once_with_the_parse_error(monkeypatch):
    c, calls = _client(monkeypatch, ["Sure! Here are the panels: scene one; scene two", GOOD])
    out = asyncio.run(c.generate_storyboard("story", 3))
    assert out["panels"][0]["scene"] == "s"
    retry = calls[1]["messages"]
    assert retry[-2]["role"] == "assistant"
    assert "not valid JSON" in retry[-1]["content"]


def test_gives_up_with_a_clear_error(monkeypatch):
    c, _ = _client(monkeypatch, ["nope", "still nope"])
    out = asyncio.run(c.generate_storyboard("story", 3))
    assert out["panels"] == []
    assert "invalid JSON" in out["error"] and "test-model" in out["error"]


def test_other_http_errors_are_not_retried(monkeypatch):
    c, calls = _client(monkeypatch, [oc.LLMHTTPError(401, "bad key")])
    out = asyncio.run(c.generate_storyboard("story", 3))
    assert "401" in out["error"]
    assert len(calls) == 1
