"""A ``CAPTION: `` line of a panel's dialogue (also ``NARRATION: ``,
``NARRATOR: ``, ``旁白：``; how a writer's script read by the storyboard
gives its captions) is lettered as one narration box without the label, not
as a speech balloon per sentence; it has no speaker. An empty caption is no
box. Other lines are lettered as before.

Run: python -m pytest backend/tests/test_caption_boxes.py -q
"""
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.assembly import build_page, caption_text, panel_dialogue  # noqa: E402


def _balloons(dialogue, vertical=False):
    project = {"panels": [{"id": "panel_1", "scene": "Jade at the window", "characters": ["Jade"],
                           "dialogue": dialogue, "image": "/api/assets/file/a1"}]}
    page, _ = build_page({"template": {"kind": "builtin", "id": "manga-2h"}, "panel_ids": ["panel_1"],
                          "bubbles": {"vertical": vertical}}, project)
    return [e for e in page["elements"] if e["type"] == "bubble"]


def test_caption_is_a_narration_box():
    els = _balloons("CAPTION: JADE'S APARTMENT — 11:07 P.M.\nJade: Not again!")
    assert [(e["bubbleType"], e["text"]) for e in els] == [
        ("narration", "JADE'S APARTMENT — 11:07 P.M."), ("speech", "Not again!")]
    assert "speaker" not in els[0] and els[1]["speaker"] == "Jade"
    assert all(e["auto"] for e in els)


def test_a_caption_stays_one_box():
    els = _balloons("CAPTION: Late! Again? Always.")
    assert [(e["bubbleType"], e["text"]) for e in els] == [("narration", "Late! Again? Always.")]


@pytest.mark.parametrize("line", ["CAPTION:", "CAPTION:   ", "Narration:"])
def test_an_empty_caption_is_no_box(line):
    assert [e["text"] for e in _balloons(line + "\nJade: Hi.")] == ["Hi."]


@pytest.mark.parametrize("line,text", [
    ("CAPTION: Dawn.", "Dawn."), ("caption : Dawn.", "Dawn."), ("NARRATION: Dawn.", "Dawn."),
    ("Narrator: Dawn.", "Dawn."), ("旁白：黎明。", "黎明。"),
    ("Jade: Dawn.", None), ("Captions are hard.", None), ("Time: 3 p.m.", None)])
def test_caption_text(line, text):
    assert caption_text(line) == text


def test_vertical_lettering_too():
    els = _balloons("CAPTION: 长安·卦摊", vertical=True)
    assert [(e["bubbleType"], e["text"], e["direction"]) for e in els] == [("narration", "长安·卦摊", "vertical")]


def test_a_caption_is_nobodys():
    assert panel_dialogue("CAPTION: Dawn.", ["Jade"]) == [(None, "CAPTION: Dawn.", None)]
