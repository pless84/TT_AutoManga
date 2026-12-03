"""Every panel the API hands out carries a ``prompt`` object (the Prompt Lab
crashed on agent-written panels without one)."""
import json
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))


@pytest.fixture
def mgr(tmp_path, monkeypatch):
    from backend.storage import manager as mgr
    (tmp_path / "projects").mkdir()
    monkeypatch.setattr(mgr, "PROJECTS_DIR", tmp_path / "projects")
    return mgr


def test_save_fills_a_missing_prompt(mgr):
    saved = mgr.storage.save_project({"id": "p1", "panels": [
        {"id": "panel_1", "scene": "a"},
        {"id": "panel_2", "scene": "b", "prompt": None},
        {"id": "panel_3", "scene": "c", "prompt": {"turbo": "kept"}},
    ]})
    assert [p["prompt"] for p in saved["panels"]] == [{}, {}, {"turbo": "kept"}]
    on_disk = json.loads((mgr.PROJECTS_DIR / "p1" / "project.json").read_text())
    assert on_disk["panels"][0]["prompt"] == {}


def test_load_fills_a_missing_prompt_in_an_old_file(mgr):
    d = mgr.PROJECTS_DIR / "old"
    d.mkdir()
    (d / "project.json").write_text(json.dumps(
        {"id": "old", "panels": [{"id": "panel_1", "scene": "a", "prompt": "x"}]}))
    assert mgr.storage.load_project("old")["panels"][0]["prompt"] == {}
