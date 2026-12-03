"""LoRAs and IP-Adapter sheets go only to models that can use them
(backend/model_compat.py): an SDXL LoRA or sheet on Z-Image is skipped and
recorded, not sent (SwarmUI ignores the LoRA and fetches an SD1.5 adapter
for the sheet, which can fail the whole picture).

Run: python -m pytest backend/tests/test_model_compat.py -q
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.tests.test_character_refs import NOVA, PRESET, SHEET, client  # noqa: E402,F401

SDXL = "stable-diffusion-xl-v1-base"
MODELS = {"zimage/z_image_turbo_bf16": "z-image", "stylized/arthemycomics_v80": SDXL,
          "old/sd09": "stable-diffusion-xl-v0_9-base", "sd15/anything": "stable-diffusion-v1"}
LORAS = {"secondfloor/sf_nova": SDXL + "/lora", "secondfloor/sf_mara": SDXL + "/lora",
         "style/inkwash": SDXL + "/lora", "wan/motion": "wan-2_1-text2video-14b/lora"}


@pytest.fixture
def library(tmp_path, monkeypatch):
    """Nova: an SDXL LoRA and a sheet guiding her solo panels."""
    import json
    import backend.api.characters as chars_mod
    import backend.prompting as prompting
    from backend.core.config import settings
    f = tmp_path / "characters.json"
    nova = {**NOVA, "lora": {"name": "SecondFloor/sf_nova", "weight": 0.8, "trigger": None}}
    f.write_text(json.dumps([nova]), encoding="utf-8")
    monkeypatch.setattr(prompting, "_CHARACTERS_FILE", f)
    monkeypatch.setattr(chars_mod, "CHARACTERS_FILE", f)
    monkeypatch.setattr(settings.swarmui, "ipadapterPreset", PRESET)
    return f


@pytest.fixture
def archs(monkeypatch):
    from backend import model_compat

    async def fetch():
        return dict(MODELS), dict(LORAS)
    monkeypatch.setattr(model_compat, "_fetch", fetch)
    model_compat.clear_cache()


# --- rules ----------------------------------------------------------------------

def test_family():
    from backend.model_compat import family
    assert family(SDXL) == family("stable-diffusion-xl-v0_9-base") == family(SDXL + "/lora") == "sdxl"
    assert family("stable-diffusion-v1/lora") == "sd1"
    assert family("z-image") == "z-image" and family("Z-Image/lora") == "z-image"
    assert family("") is None and family(None) is None


def test_lora_and_ipadapter_fit():
    from backend.model_compat import ipadapter_fits, lora_fits
    assert lora_fits(SDXL, SDXL + "/lora") and lora_fits("stable-diffusion-xl-v0_9-base", SDXL + "/lora")
    assert not lora_fits("z-image", SDXL + "/lora")
    assert not lora_fits(SDXL, "wan-2_1-text2video-14b/lora")
    # unknown on either side: sent as before
    assert lora_fits(None, SDXL + "/lora") and lora_fits("z-image", None)
    assert ipadapter_fits(SDXL) and ipadapter_fits("stable-diffusion-v1") and ipadapter_fits(None)
    assert not ipadapter_fits("z-image") and not ipadapter_fits("qwen-image")


def test_lookup_names_ignore_extension_and_case(archs):
    import asyncio
    from backend.model_compat import lookup
    m = asyncio.run(lookup())
    assert m.model("ZImage/z_image_turbo_bf16.safetensors") == "z-image"
    assert m.lora("SecondFloor/sf_nova") == SDXL + "/lora"
    assert m.model("nope") is None and m.model(None) is None and m.lora("nope") is None


def test_lookup_cached_and_failure_is_unknown(monkeypatch):
    import asyncio
    from backend import model_compat
    calls = []

    async def boom():
        calls.append(1)
        raise RuntimeError("SwarmUI down")
    monkeypatch.setattr(model_compat, "_fetch", boom)
    model_compat.clear_cache()
    m = asyncio.run(model_compat.lookup())
    assert m.model("ZImage/z_image_turbo_bf16") is None
    asyncio.run(model_compat.lookup())
    assert len(calls) == 1          # a failure is cached too, not retried per picture


# --- the one generation path -------------------------------------------------------

def _solo(c):
    r = c.post("/api/agent/projects", json={"name": "z", "panels": [
        {"scene": "solo", "characters": ["Nova"], "dialogue": ""}]})
    project = r.json()["project"]
    return project["id"], project["panels"][0]["id"]


def test_zimage_skips_sdxl_lora_trigger_and_sheet(client, archs):
    c, captured = client
    pid, panel = _solo(c)
    r = c.post("/api/agent/generate", json={
        "project_id": pid, "panel_id": panel, "prompt": "rooftop", "prompt_format": "prose",
        "model": "ZImage/z_image_turbo_bf16.safetensors",
        "loras": [{"name": "style/inkwash", "weight": 0.4}]})
    assert r.status_code == 200, r.text
    assert not captured.get("loras")
    assert "sfnova" not in captured["prompt"]
    assert "prompt_images" not in captured and "ipadapter" not in captured
    inj = r.json()["injected"]
    assert not [i for i in inj if i["kind"] in ("lora", "reference")]
    skipped = [i for i in inj if i["kind"].endswith("-skipped")]
    assert {(i["kind"], i["name"]) for i in skipped} == {
        ("lora-skipped", "SecondFloor/sf_nova"), ("lora-skipped", "style/inkwash"),
        ("reference-skipped", "Nova")}
    assert all("z-image" in i["reason"] for i in skipped)
    lora = next(i for i in skipped if i["name"] == "SecondFloor/sf_nova")
    assert "stable-diffusion-xl" in lora["reason"]


def test_sdxl_model_keeps_everything(client, archs):
    c, captured = client
    pid, panel = _solo(c)
    r = c.post("/api/agent/generate", json={
        "project_id": pid, "panel_id": panel, "prompt": "rooftop",
        "model": "Stylized/arthemyComics_v80",
        "loras": [{"name": "style/inkwash", "weight": 0.4}, {"name": "wan/motion", "weight": 1}]})
    assert r.status_code == 200, r.text
    assert {l.name for l in captured["loras"]} == {"style/inkwash", "SecondFloor/sf_nova"}
    assert "sfnova" in captured["prompt"] and captured["prompt_images"] == [SHEET]
    skipped = [i for i in r.json()["injected"] if i["kind"].endswith("-skipped")]
    assert [(i["kind"], i["name"]) for i in skipped] == [("lora-skipped", "wan/motion")]


def test_unknown_architectures_send_as_before(client):
    """SwarmUI unreachable for the lookup (the autouse stub): nothing skipped."""
    c, captured = client
    pid, panel = _solo(c)
    r = c.post("/api/agent/generate", json={
        "project_id": pid, "panel_id": panel, "prompt": "rooftop",
        "model": "ZImage/z_image_turbo_bf16.safetensors"})
    assert r.status_code == 200, r.text
    assert {l.name for l in captured["loras"]} == {"SecondFloor/sf_nova"}
    assert captured["prompt_images"] == [SHEET]
    assert not [i for i in r.json()["injected"] if i["kind"].endswith("-skipped")]


def test_assets_generate_skips_too(client, archs):
    c, captured = client
    pid, panel = _solo(c)
    c.put(f"/api/agent/projects/{pid}/settings",
          json={"model": "ZImage/z_image_turbo_bf16.safetensors"})
    r = c.post("/api/assets/swarmui/generate", json={"project_id": pid, "panel_id": panel, "prompt": "p"})
    assert r.status_code == 200, r.text
    assert not captured.get("loras") and "prompt_images" not in captured
