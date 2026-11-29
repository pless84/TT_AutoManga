"""Character prompt blocks injected into a panel's prompt: a panel showing
several people never gets a block's ``solo`` tag (two "1x, solo" blocks make
the model merge the characters into one person).

Run: python -m pytest backend/tests/test_character_blocks.py -q
"""
import json
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

JACK = {"id": "c1", "name": "Jack", "appearance": "1boy, solo, mature man, black glasses"}
HELLEN = {"id": "c2", "name": "Hellen", "appearance": "1girl, Solo Focus, blonde ponytail, solo"}
ONLY_SOLO = {"id": "c3", "name": "Kai", "appearance": "solo"}


@pytest.fixture
def prompting(tmp_path, monkeypatch):
    import backend.prompting as mod
    f = tmp_path / "characters.json"
    f.write_text(json.dumps([JACK, HELLEN, ONLY_SOLO]), encoding="utf-8")
    monkeypatch.setattr(mod, "_CHARACTERS_FILE", f)
    return mod


def test_solo_panel_keeps_the_block(prompting):
    assert prompting.blocks_for_panel({}, {"characters": ["Jack"]}) == [JACK["appearance"]]
    # the same name twice is still one person
    assert prompting.blocks_for_panel({}, {"characters": ["Jack", " jack "]}) == [JACK["appearance"]] * 2


def test_multi_character_panel_drops_solo(prompting):
    assert prompting.blocks_for_panel({}, {"characters": ["Jack", "Hellen"]}) == [
        "1boy, mature man, black glasses",
        "1girl, blonde ponytail",
    ]


def test_block_of_only_solo_is_skipped(prompting):
    assert prompting.blocks_for_panel({}, {"characters": ["Jack", "Kai"]}) == ["1boy, mature man, black glasses"]


def test_project_blocks_are_cleaned_too(prompting):
    project = {"settings": {"characters": [{"name": "Jack", "prompt_block": "1boy, solo, red scarf"}]}}
    assert prompting.blocks_for_panel(project, {"characters": ["Jack", "Hellen"]})[0] == "1boy, red scarf"


# --- who is in the picture (cast_composition) --------------------------------

def test_two_people_get_count_up_front_and_places(prompting):
    blocks = prompting.blocks_for_panel({}, {"characters": ["Hellen", "Jack"]})
    cast = prompting.cast_composition(blocks)
    assert cast["head"] == "1boy, 1girl, two people, both visible, side by side"
    # each block placed, without its own count tag (stated once, up front)
    assert cast["blocks"] == ["on the left blonde ponytail", "on the right mature man, black glasses"]
    for tag in ("solo", "crowd", "2girls", "2boys", "3girls"):
        assert tag in cast["negative"]
    assert "1girl, woman" not in cast["negative"]


def test_same_gender_pair_and_trio(prompting):
    p = prompting
    two = p.cast_composition(["1girl, red hair", "1girl, blue hair"])
    assert two["head"].startswith("2girls, two people")
    assert "1boy, man, male, beard" in two["negative"] and "2girls" not in two["negative"]
    three = p.cast_composition(["1girl, a", "1boy, b", "1boy, c"])
    assert three["head"] == "2boys, 1girl, 3 people, all visible, side by side"
    assert [b.split(" b")[0].split(" a")[0].split(" c")[0] for b in three["blocks"]] == [
        "on the left", "in the middle", "on the right"]


def test_solo_panel_only_gets_negatives(prompting):
    cast = prompting.cast_composition(["1boy, solo, mature man"])
    assert cast["head"] == "" and cast["blocks"] == ["1boy, solo, mature man"]
    assert "two people" in cast["negative"] and "1girl, woman, female" in cast["negative"]


def test_prompt_with_its_own_count_is_left_alone(prompting):
    # a converted comic panel already says "1boy, 1girl, two people ..."
    cast = prompting.cast_composition(["1girl, red hair", "1boy, beard"], "1boy, 1girl, two people, cafe")
    assert cast["head"] == "" and cast["blocks"] == ["1girl, red hair", "1boy, beard"]
    assert "solo" in cast["negative"]


def test_unknown_gender_still_says_two_people(prompting):
    cast = prompting.cast_composition(["red hair", "1boy, beard"])
    assert cast["head"] == "two people, both visible, side by side"
    assert "2girls" not in cast["negative"] and "solo" in cast["negative"]
    assert prompting.cast_composition([])["head"] == ""
    # a name listed twice is one person
    assert prompting.cast_composition(["1boy, x", "1boy, x"])["head"] == ""
