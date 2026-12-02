"""Re-lettering a page in place (assembly.reletter_page and
POST /api/agent/projects/{id}/pages/{page}/reletter): frames, pictures and
SFX stay; the auto balloons are replaced from the panels' current dialogue."""
import copy

import pytest

from backend import faces
from backend.assembly import build_page, image_key, reletter_page


def _project(dialogues=("Hello there.", "Goodbye.")):
    return {"panels": [
        {"id": f"panel_{i + 1}", "scene": "s", "dialogue": d, "image": f"/api/assets/file/a{i + 1}"}
        for i, d in enumerate(dialogues)]}


def _build(project, reading="rtl", template="manga-2h", ids=("panel_1", "panel_2"), **kw):
    page, _ = build_page({"template": {"kind": "builtin", "id": template}, "panel_ids": list(ids),
                          "reading": reading}, project, **kw)
    return page


def _bubbles(page):
    return [e for e in page["elements"] if e.get("type") == "bubble"]


def _geometry(el):
    return {k: v for k, v in el.items() if k not in ("id", "zIndex")}


def test_build_page_marks_auto_balloons_and_stores_reading():
    page = _build(_project(), reading="ltr")
    assert page["reading"] == "ltr"
    bubbles = _bubbles(page)
    assert len(bubbles) == 2 and all(b["auto"] is True for b in bubbles)
    assert not any("auto" in e for e in page["elements"] if e["type"] != "bubble")


def test_reletter_with_unchanged_dialogue_places_the_same_balloons():
    found = faces.Faces(300, 900, [(0.3, 0.2, 0.7, 0.4)])
    project = _project()
    page = _build(project, faces_of=lambda src: found)
    before = sorted((_geometry(b) for b in _bubbles(page)), key=repr)
    again, warnings = reletter_page(copy.deepcopy(page), project, lambda src: found)
    assert warnings == []
    assert sorted((_geometry(b) for b in _bubbles(again)), key=repr) == before


def test_reletter_replaces_auto_balloons_with_new_dialogue():
    project = _project()
    page = _build(project)
    old_ids = {b["id"] for b in _bubbles(page)}
    frames = [copy.deepcopy(e) for e in page["elements"] if e["type"] == "image"]
    project["panels"][0]["dialogue"] = "Something new!"
    project["panels"][1]["dialogue"] = "First line.\nSecond line."
    page, warnings = reletter_page(page, project)
    assert warnings == []
    texts = sorted(b["text"] for b in _bubbles(page))
    assert texts == ["First line.", "Second line.", "Something new!"]
    assert not old_ids & {b["id"] for b in _bubbles(page)}
    assert [e for e in page["elements"] if e["type"] == "image"] == frames
    top = max(e["zIndex"] for e in page["elements"] if e["type"] != "bubble")
    assert all(b["zIndex"] > top and b["auto"] for b in _bubbles(page))


def test_reletter_keeps_hand_added_bubbles_and_sfx_text():
    project = _project()
    page = _build(project)
    frame = next(e for e in page["elements"] if e["type"] == "image")
    hand = {"id": "hand", "type": "bubble", "text": "mine", "x": frame["x"] + 5, "y": frame["y"] + 5,
            "width": 10, "height": 5, "zIndex": 50}
    sfx = {"id": "sfx", "type": "text", "content": "BAM", "x": frame["x"] + 5, "y": frame["y"] + 20,
           "width": 10, "height": 5, "zIndex": 51}
    page["elements"] += [dict(hand), dict(sfx)]
    project["panels"][0]["dialogue"] = "Changed."
    page, _ = reletter_page(page, project)
    els = {e["id"]: e for e in page["elements"]}
    assert els["hand"] == hand and els["sfx"] == sfx
    assert sorted(b["text"] for b in _bubbles(page) if b.get("auto")) == ["Changed.", "Goodbye."]
    assert min(b["zIndex"] for b in _bubbles(page) if b.get("auto")) > 51


def test_legacy_page_without_marks_removes_only_bubbles_inside_matched_frames():
    project = _project()
    page = _build(project)
    for b in _bubbles(page):
        del b["auto"]
    del page["reading"]
    outside = {"id": "out", "type": "bubble", "text": "caption", "x": 0, "y": 0, "width": 0.5, "height": 0.5}
    page["elements"].append(dict(outside))
    old_ids = {b["id"] for b in _bubbles(page)} - {"out"}
    page, _ = reletter_page(page, project)
    ids = {b["id"] for b in _bubbles(page)}
    assert "out" in ids and not old_ids & ids
    assert sorted(b["text"] for b in _bubbles(page) if b.get("auto")) == ["Goodbye.", "Hello there."]


def test_reletter_keeps_the_replaced_balloons_direction_and_font_size():
    project = _project()
    page, _ = build_page({"template": {"kind": "builtin", "id": "manga-2h"}, "panel_ids": ["panel_1", "panel_2"],
                          "bubbles": {"vertical": False, "fontSize": 18}}, project)
    assert {b["direction"] for b in _bubbles(page)} == {"horizontal"}
    project["panels"][0]["dialogue"] = "Something else entirely."
    page, _ = reletter_page(page, project)
    assert {b["direction"] for b in _bubbles(page)} == {"horizontal"}
    assert max(b["fontSize"] for b in _bubbles(page)) == 18


@pytest.mark.parametrize("dialogue,direction", [("Hello there.", "horizontal"), ("你好。", "vertical")])
def test_reletter_with_no_balloons_goes_vertical_only_for_cjk(dialogue, direction):
    project = _project((dialogue, dialogue))
    page = _build(project)
    page["elements"] = [e for e in page["elements"] if e["type"] != "bubble"]
    page, _ = reletter_page(page, project)
    assert {b["direction"] for b in _bubbles(page)} == {direction}


@pytest.mark.parametrize("reading", ["rtl", "ltr"])
def test_reading_is_inferred_from_frames_when_not_stored(reading):
    project = _project(("One.", "Two."))
    page = _build(project, reading=reading)
    del page["reading"]
    page, _ = reletter_page(page, project)
    order = [b["text"] for b in sorted(_bubbles(page), key=lambda b: b["zIndex"])]
    assert order == ["One.", "Two."]        # lettered in the inferred reading order
    xs = {b["text"]: b["x"] for b in _bubbles(page)}
    assert (xs["One."] > xs["Two."]) == (reading == "rtl")


def test_stored_reading_wins():
    project = _project(("One.", "Two."))
    page = _build(project, reading="ltr")
    page, _ = reletter_page(page, project)
    order = [b["text"] for b in sorted(_bubbles(page), key=lambda b: b["zIndex"])]
    assert order == ["One.", "Two."]


def test_frame_without_a_panel_is_untouched():
    project = _project()
    page = _build(project)
    frame = next(e for e in page["elements"] if e["type"] == "image" and e["src"].endswith("a2"))
    frame["src"] = "/api/assets/file/other"
    own = next(b for b in _bubbles(page) if b["text"] == "Goodbye.")
    project["panels"][0]["dialogue"] = "New."
    page, warnings = reletter_page(page, project)
    assert own in page["elements"]
    assert sorted(b["text"] for b in _bubbles(page)) == ["Goodbye.", "New."]
    assert any("without a matching panel" in w for w in warnings)


def test_panel_without_dialogue_warns_and_thumbnail_urls_match():
    project = _project(("", "Hi."))
    page = _build(project)
    for e in page["elements"]:
        if e["type"] == "image":
            e["src"] = "http://example.test" + e["src"] + "?w=256"
    page, warnings = reletter_page(page, project)
    assert [b["text"] for b in _bubbles(page)] == ["Hi."]
    assert warnings == ["panel panel_1: no dialogue"]


def test_bad_options_are_refused():
    project = _project()
    page = _build(project)
    with pytest.raises(ValueError):
        reletter_page(page, project, opts={"fontSize": 3})
    with pytest.raises(ValueError):
        reletter_page(page, project, opts={"aimTails": "yes"})


def test_image_key():
    assert image_key("https://h:1/api/assets/file/x?w=128") == "/api/assets/file/x"
    assert image_key("/a?w=1&v=2") == "/a?v=2"
    assert image_key("data:image/png;base64,AA?w=1") == "data:image/png;base64,AA?w=1"


# --- endpoint ---------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend.storage import asset_store as astore_mod
    from backend.storage import manager as mgr

    (tmp_path / "projects").mkdir()
    monkeypatch.setattr(mgr, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(astore_mod, "asset_store",
                        astore_mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json"))
    from backend.main import app
    return TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))


def test_endpoint_reletters_and_saves(client):
    c = client
    pid = c.post("/api/agent/projects", json={"name": "p"}).json()["project"]["id"]
    c.put(f"/api/agent/projects/{pid}/panels", json={"panels": [
        {"scene": "s", "dialogue": "Old line.", "image": "/api/assets/file/a1"}]})
    page = c.post(f"/api/agent/projects/{pid}/pages", json={
        "template": {"kind": "builtin", "id": "photo-full"}, "panel_ids": ["panel_1"]}).json()["page"]
    assert page["reading"] == "rtl"
    c.patch(f"/api/agent/projects/{pid}/panels/panel_1", json={"dialogue": "New line."})

    r = c.post(f"/api/agent/projects/{pid}/pages/{page['id']}/reletter")
    assert r.status_code == 200, r.text
    assert [b["text"] for b in _bubbles(r.json()["page"])] == ["New line."]
    stored = c.get(f"/api/agent/projects/{pid}/pages/{page['id']}").json()["page"]
    assert [b["text"] for b in _bubbles(stored)] == ["New line."]

    r = c.post(f"/api/agent/projects/{pid}/pages/{page['id']}/reletter", json={"bubbles": {"aimTails": False}})
    assert r.status_code == 200
    assert c.post(f"/api/agent/projects/{pid}/pages/{page['id']}/reletter",
                  json={"bubbles": {"mode": "none"}}).status_code == 400
    assert c.post(f"/api/agent/projects/{pid}/pages/nope/reletter").status_code == 404
    assert c.post("/api/agent/projects/missing/pages/nope/reletter").status_code == 404


def test_endpoint_looks_for_faces_before_the_lock(client, monkeypatch):
    c = client
    pid = c.post("/api/agent/projects", json={"name": "p"}).json()["project"]["id"]
    c.put(f"/api/agent/projects/{pid}/panels", json={"panels": [
        {"scene": "s", "dialogue": "Line.", "image": "/api/assets/file/a1"},
        {"scene": "s", "dialogue": "Unused.", "image": "/api/assets/file/a9"}]})
    page = c.post(f"/api/agent/projects/{pid}/pages", json={
        "template": {"kind": "builtin", "id": "photo-full"}, "panel_ids": ["panel_1"]}).json()["page"]
    looked = []
    monkeypatch.setattr(faces, "_model_stamp", lambda: ("model", 1, 1))
    monkeypatch.setattr(faces, "faces_of", lambda src, detect=True: looked.append((src, detect)))
    assert c.post(f"/api/agent/projects/{pid}/pages/{page['id']}/reletter").status_code == 200
    assert ("/api/assets/file/a1", True) in looked
    assert not any(src.endswith("a9") for src, _ in looked)
