"""An off-panel speaker's line (``Maya: ...`` on a panel Maya isn't in, as a
writer's script read by the storyboard gives it for MAYA (O.S.)) is lettered
without its ``Maya:`` label, and its balloon is nobody's in this panel. A
label that names nobody of the story ("Time: 3 p.m.") is kept as it was.

Run: python -m pytest backend/tests/test_off_panel_labels.py -q
"""
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.assembly import build_page, panel_dialogue  # noqa: E402


def _project(dialogue, settings=None):
    return {
        "panels": [
            {"id": "panel_1", "scene": "Jade at the window", "characters": ["Jade"],
             "dialogue": dialogue, "image": "/api/assets/file/a1"},
            {"id": "panel_2", "scene": "Maya on the slope", "characters": ["Maya"],
             "dialogue": "", "image": "/api/assets/file/a2"},
        ],
        "settings": settings or {},
    }


def _balloons(project):
    page, _ = build_page({"template": {"kind": "builtin", "id": "manga-2h"},
                          "panel_ids": ["panel_1"], "vertical": False}, project)
    return [e for e in page["elements"] if e["type"] == "bubble"]


def test_off_panel_label_is_dropped():
    els = _balloons(_project("Maya: Next winter, same table.\nJade: Okay!"))
    assert [e["text"] for e in els] == ["Next winter, same table.", "Okay!"]
    assert "speaker" not in els[0] and els[1]["speaker"] == "Jade"


def test_a_name_from_the_character_blocks_counts_too():
    project = _project("Kai: Over here!", {"characters": [{"name": "Kai", "prompt_block": "1boy"}]})
    assert [e["text"] for e in _balloons(project)] == ["Over here!"]


def test_a_label_of_nobody_in_the_story_stays():
    assert [e["text"] for e in _balloons(_project("Time: 3 p.m."))] == ["Time: 3 p.m."]


def test_off_panel_lines_are_nobodys():
    said = panel_dialogue("Maya: Wait! Look ahead!", ["Jade"], voices=["Maya"])
    assert said == [(None, "Wait!", None), (None, " Look ahead!", None)]
    # the panel's own character still speaks for herself
    assert panel_dialogue("Jade: Okay!", ["Jade"], voices=["Maya"]) == [("Jade", "Okay!", "Jade")]
