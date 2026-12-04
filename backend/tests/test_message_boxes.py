"""A phone's line in a panel's dialogue (``Phone: where are you?``, as a
writer's script read by the storyboard gives ``PHONE:``; also Message, Text
message, SMS, Email, Notification, Chat) is lettered as one message box: a
narration box in the Comics importer's screen-text colours, left-aligned,
without the label and without a speaker. Other lines are lettered as before.

Run: python -m pytest backend/tests/test_message_boxes.py -q
"""
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.assembly import MESSAGE_STYLE, build_page, lettering  # noqa: E402


def _balloons(dialogue):
    project = {"panels": [{"id": "panel_1", "scene": "Jade at the window", "characters": ["Jade"],
                           "dialogue": dialogue, "image": "/api/assets/file/a1"}]}
    page, _ = build_page({"template": {"kind": "builtin", "id": "manga-2h"}, "panel_ids": ["panel_1"],
                          "bubbles": {"vertical": False}}, project)
    return [e for e in page["elements"] if e["type"] == "bubble"]


def test_phone_line_is_a_message_box():
    els = _balloons("Phone: where are you? I'm at the cafe!\nJade: Not again.")
    assert [(e["bubbleType"], e["text"]) for e in els] == [
        ("narration", "where are you? I'm at the cafe!"), ("speech", "Not again.")]
    assert {k: els[0][k] for k in MESSAGE_STYLE} == MESSAGE_STYLE
    assert "speaker" not in els[0] and els[1]["backgroundColor"] == "#ffffff"


def test_an_empty_message_is_no_box():
    assert [e["text"] for e in _balloons("PHONE:\nJade: Hi.")] == ["Hi."]


@pytest.mark.parametrize("line,out", [
    ("Phone: hi", ("message", "hi")), ("TEXT MESSAGE: hi", ("message", "hi")),
    ("Message: hi", ("message", "hi")), ("SMS: hi", ("message", "hi")),
    ("E-mail: hi", ("message", "hi")), ("Email: hi", ("message", "hi")),
    ("Notification: hi", ("message", "hi")), ("Chat: hi", ("message", "hi")),
    ("CAPTION: Dawn.", ("narration", "Dawn.")),
    ("Jade: hi", ("speech", "Jade: hi")), ("Phones ring.", ("speech", "Phones ring.")),
    ("Radio: storm warning", ("speech", "Radio: storm warning"))])
def test_lettering(line, out):
    assert lettering(line) == out
