"""Speaker labels with a note in brackets, as an LLM storyboard or a script
writes them, are lettered without the label:

- ``Jade (thought): x`` is a thought bubble, ``(whisper)`` a whisper balloon;
- ``(V.O.)``, ``(O.S.)`` and the like are off-panel voices: no speaker;
- any other note (``(gritting teeth)``) is dropped;
- a label that is a character's own name (``Maya (younger)``) is not a note;
- SFX lines get no balloon;
- a phone's line that is a stage direction (``(screen reads: '...')``) shows
  only the words.

Run: python -m pytest backend/tests/test_label_notes.py -q
"""
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.assembly import build_page, label_notes, lettering, names_a_speaker  # noqa: E402


def _panel(dialogue, characters=("Jade",)):
    return {"id": "panel_1", "scene": "x", "characters": list(characters),
            "dialogue": dialogue, "image": "/api/assets/file/a1"}


def _balloons(dialogue, characters=("Jade",)):
    page, _ = build_page({"template": {"kind": "builtin", "id": "manga-2h"}, "panel_ids": ["panel_1"],
                          "bubbles": {"vertical": False}}, {"panels": [_panel(dialogue, characters)]})
    return [(e["bubbleType"], e["text"], e.get("speaker")) for e in page["elements"] if e["type"] == "bubble"]


def test_thought_and_whisper():
    assert _balloons("Jade (thought): The pixels don't feel real.\nJade (whisper): Easy now.") == [
        ("thought", "The pixels don't feel real.", "Jade"), ("whisper", "Easy now.", "Jade")]


@pytest.mark.parametrize("note", ["V.O.", "O.S.", "OS", "off-panel", "off", "phone", "radio"])
def test_off_panel_voice(note):
    # also for a character of the panel: the voice comes from elsewhere
    assert _balloons(f"Jade ({note}): Look ahead.") == [("speech", "Look ahead.", None)]
    assert _balloons(f"Maya ({note}): Look ahead.") == [("speech", "Look ahead.", None)]


def test_other_notes_are_dropped():
    assert _balloons("Jade (gritting teeth): Hold on!") == [("speech", "Hold on!", "Jade")]
    assert _balloons("Maya (shout): Not at your feet!") == [("speech", "Not at your feet!", None)]


def test_thought_left_is_a_thought():
    assert _balloons("Jade (thought left): Left.")[0][0] == "thought"


def test_a_name_with_brackets_is_not_a_note():
    assert _balloons("Maya (younger): Me too.", ["Maya (younger)"]) == [("speech", "Me too.", "Maya (younger)")]


def test_sfx_lines_get_no_balloon():
    assert _balloons("SFX: KRRRK\nJade: Hi.\nSFX (distant): BOOM\nsound effect: whoosh") == [
        ("speech", "Hi.", "Jade")]
    assert _balloons("SFX: KRRRK") == []


def test_label_notes():
    text, notes, named = label_notes("Jade (thought): a\n\nSFX: b\nMaya: c\nKai (O.S.): d", ["Jade"])
    assert text == "Jade: a\nMaya: c\nKai: d" and notes == ["thought", "", "off"] and named == ["Jade", "Kai"]


@pytest.mark.parametrize("line,text", [
    ("Phone: (screen reads: 'Forecast is for a week of high pressure...')", "Forecast is for a week of high pressure..."),
    ('Phone: (the screen shows: "storm warning")', "storm warning"),
    ("Phone: (reads: hi)", "hi"),
    ("Phone: where are you?", "where are you?"),
    ("Phone: (buzzing)", "buzzing")])
def test_phone_stage_direction(line, text):
    assert lettering(line) == ("message", text)


def test_a_noted_label_names_a_speaker():
    assert names_a_speaker({"panels": []}, _panel("Jade (thought): hi"), lambda: {})
    assert not names_a_speaker({"panels": []}, _panel("Jade (V.O.): hi"), lambda: {})
