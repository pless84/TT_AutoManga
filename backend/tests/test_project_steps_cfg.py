"""A project's own sampling steps and CFG scale (settings.steps/cfgScale):
set, cleared and validated through PUT /api/agent/projects/{id}/settings, and
used by generation.generate() when a request names none.

Run: python -m pytest backend/tests/test_project_steps_cfg.py -q
"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture
def env(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.storage import asset_store as astore_mod
    from backend.storage import manager as mgr
    import backend.api.agent as agent_mod
    from backend.tests._fixtures import solid_png

    (tmp_path / "projects").mkdir()
    monkeypatch.setattr(mgr, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(astore_mod, "asset_store",
                        astore_mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json"))
    seen = []

    async def fake(**kw):
        seen.append((kw.get("steps"), kw.get("cfg_scale")))
        return {"success": True, "image": solid_png((1, 2, 3)), "path": "mock"}

    monkeypatch.setattr(agent_mod.swarm_client, "generate_image", AsyncMock(side_effect=fake))
    from backend.main import app
    c = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    pid = c.post("/api/agent/projects", json={"name": "s"}).json()["project"]["id"]
    return c, pid, seen


def _put(c, pid, body):
    return c.put(f"/api/agent/projects/{pid}/settings", json=body)


def test_steps_and_cfg_are_set_and_cleared(env):
    c, pid, _ = env
    s = _put(c, pid, {"steps": 9, "cfgScale": 1}).json()["settings"]
    assert s["steps"] == 9 and s["cfgScale"] == 1
    # other updates leave them alone
    s = _put(c, pid, {"style": "ink"}).json()["settings"]
    assert s["steps"] == 9 and s["cfgScale"] == 1
    s = _put(c, pid, {"steps": 0, "cfgScale": 0}).json()["settings"]
    assert "steps" not in s and "cfgScale" not in s
    stored = c.get(f"/api/agent/projects/{pid}").json()["project"]["settings"]
    assert "steps" not in stored and "cfgScale" not in stored


@pytest.mark.parametrize("body", [{"steps": 151}, {"steps": -1}, {"cfgScale": 30.5},
                                  {"cfgScale": -0.5}])
def test_out_of_range_is_400(env, body):
    c, pid, _ = env
    assert _put(c, pid, body).status_code == 400


def test_bounds_are_allowed(env):
    c, pid, _ = env
    s = _put(c, pid, {"steps": 150, "cfgScale": 30}).json()["settings"]
    assert s["steps"] == 150 and s["cfgScale"] == 30
    s = _put(c, pid, {"steps": 1, "cfgScale": 0.5}).json()["settings"]
    assert s["steps"] == 1 and s["cfgScale"] == 0.5


def test_generate_resolves_request_then_project_then_global(env):
    from backend.core.config import settings
    c, pid, seen = env
    body = {"project_id": pid, "prompt": "x", "apply_to_panel": False}
    g_steps, g_cfg = settings.swarmui.currentSteps, settings.swarmui.currentCfgScale
    assert (g_steps, g_cfg) != (9, 1)

    c.post("/api/agent/generate", json=body)                      # global
    _put(c, pid, {"steps": 9, "cfgScale": 1})
    r = c.post("/api/agent/generate", json=body)                  # the project's
    c.post("/api/agent/generate", json={**body, "steps": 30, "cfg_scale": 5.5})   # the request wins
    c.post("/api/agent/generate", json={**body, "steps": 12})      # one each
    _put(c, pid, {"steps": 0, "cfgScale": 0})
    c.post("/api/agent/generate", json=body)                      # global again

    assert seen == [(g_steps, g_cfg), (9, 1), (30, 5.5), (12, 1), (g_steps, g_cfg)]
    # the asset records what was used
    asset_id = r.json()["assets"][0]["asset_id"]
    meta = c.get(f"/api/agent/assets/{asset_id}").json()
    asset = meta.get("asset", meta)
    assert asset["steps"] == 9 and asset["cfg_scale"] == 1


def test_assets_tab_generation_uses_the_project_values(env):
    c, pid, seen = env
    c.put(f"/api/agent/projects/{pid}/panels",
          json={"panels": [{"id": "p1", "scene": "rooftop", "characters": []}]})
    _put(c, pid, {"steps": 9, "cfgScale": 1})
    r = c.post("/api/assets/swarmui/generate",
               json={"project_id": pid, "panel_id": "p1", "prompt": "rooftop"})
    assert r.status_code == 200 and r.json()["success"], r.text
    assert seen == [(9, 1)]
