"""A library character's optional prose look (``appearanceProse``): used
instead of the tag look (``appearance``) when a generation writes prose
(prompt_format "prose", e.g. the Painted graphic novel style on Z-Image).

Run: python -m pytest backend/tests/test_prose_looks.py -q
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.tests.test_character_refs import client  # noqa: E402,F401

NOVA = {"id": "char_nova", "name": "Nova", "description": "", "appearance": "1girl, solo, blue hair",
        "appearanceProse": "a young woman with short blue hair", "age": 24, "sourcePanelIds": []}
MARA = {"id": "char_mara", "name": "Mara", "description": "", "appearance": "1girl, red hair",
        "age": 30, "sourcePanelIds": []}          # no prose look: the tags stay


@pytest.fixture
def library(tmp_path, monkeypatch):
    import backend.api.characters as chars_mod
    import backend.prompting as prompting
    f = tmp_path / "characters.json"
    f.write_text(json.dumps([NOVA, MARA]), encoding="utf-8")
    monkeypatch.setattr(prompting, "_CHARACTERS_FILE", f)
    monkeypatch.setattr(chars_mod, "CHARACTERS_FILE", f)
    return f


def test_resolve_blocks_by_format(library):
    from backend.prompting import blocks_for_panel, resolve_blocks
    assert resolve_blocks({})["nova"] == "1girl, solo, blue hair"
    assert resolve_blocks({}, prose=True)["nova"] == "a young woman with short blue hair"
    assert resolve_blocks({}, prose=True)["mara"] == "1girl, red hair"      # fallback
    panel = {"characters": ["Nova", "Mara"]}
    assert blocks_for_panel({}, panel, prose=True) == ["a young woman with short blue hair", "1girl, red hair"]


def test_project_block_wins_over_both(library):
    from backend.prompting import resolve_blocks
    project = {"settings": {"characters": [{"name": "Nova", "prompt_block": "Nova, painted"}]}}
    assert resolve_blocks(project)["nova"] == resolve_blocks(project, prose=True)["nova"] == "Nova, painted"


def test_generate_uses_prose_look_for_prose(client, library):
    c, captured = client
    r = c.post("/api/agent/projects", json={"name": "p", "panels": [
        {"scene": "solo", "characters": ["Nova"], "dialogue": ""}]})
    pid, panel = r.json()["project"]["id"], r.json()["project"]["panels"][0]["id"]
    r = c.post("/api/agent/generate", json={"project_id": pid, "panel_id": panel,
                                             "prompt": "on a bridge", "prompt_format": "prose"})
    assert r.status_code == 200, r.text
    assert "a young woman with short blue hair" in captured["prompt"]
    assert "1girl" not in captured["prompt"]
    r = c.post("/api/agent/generate", json={"project_id": pid, "panel_id": panel, "prompt": "on a bridge"})
    assert "blue hair" in captured["prompt"] and "a young woman with" not in captured["prompt"]


def test_minor_in_prose_look_counts(library):
    from backend.content_rating import character_record, classify
    lib = [{"name": "Kit", "age": None, "appearance": "1girl, brown hair",
            "appearanceProse": "a 15-year-old girl with brown hair"}]
    rec = character_record("Kit", library=lib)
    assert "15-year-old" in rec["text"]
    assert classify(rec["age"], rec["text"])["status"] == "minor"


def test_patch_prose_look(client, library):
    c, _ = client
    r = c.patch("/api/characters/char_mara", json={"appearanceProse": "  a tall woman with red hair  "})
    assert r.status_code == 200, r.text
    lib = c.get("/api/characters/").json()
    lib = lib.get("characters", lib) if isinstance(lib, dict) else lib
    assert next(x for x in lib if x["id"] == "char_mara")["appearanceProse"] == "a tall woman with red hair"
    for bad in (5, ["x"], {"a": 1}):
        assert c.patch("/api/characters/char_mara", json={"appearanceProse": bad}).status_code == 422
    assert c.patch("/api/characters/char_mara", json={"appearanceProse": None}).status_code == 200
