"""Round-3 performance paths: cached page previews (JPEG/PNG, ETag, shared
decoded images), bulk page replace, bulk asset lookup, and the Comics run
poll's project id."""
import io
import os

import pytest
from PIL import Image


@pytest.fixture
def env(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from backend.storage import asset_store as astore_mod
    from backend.storage import manager as mgr
    from backend.api.agent import output

    (tmp_path / "projects").mkdir()
    monkeypatch.setattr(mgr, "PROJECTS_DIR", tmp_path / "projects")
    store = astore_mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json")
    monkeypatch.setattr(astore_mod, "asset_store", store)
    output.preview_cache.clear()

    from backend.main import app
    c = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    return c, store


def _project_with_image(c, store):
    url = store.url_for(store.save_bytes(_png_bytes((200, 30, 30)), kind="panel")["asset_id"])
    pid = c.post("/api/agent/projects", json={"name": "p"}).json()["project"]["id"]
    c.put(f"/api/agent/projects/{pid}/panels", json={"panels": [
        {"scene": "s", "image": url}]})
    page = c.post(f"/api/agent/projects/{pid}/pages", json={
        "template": {"kind": "builtin", "id": "photo-full"},
        "panel_ids": ["panel_1"], "bubbles": {"mode": "none"}}).json()["page"]
    return pid, page["id"], url


def _png_bytes(color):
    buf = io.BytesIO()
    Image.new("RGB", (64, 96), color).save(buf, format="PNG")
    return buf.getvalue()


def _preview(c, pid, pg, **params):
    return c.get(f"/api/agent/projects/{pid}/pages/{pg}/preview.png", params=params)


# --- previews ---------------------------------------------------------------

def test_preview_formats(env):
    c, store = env
    pid, pg, _ = _project_with_image(c, store)
    png = _preview(c, pid, pg, scale=1)
    assert png.headers["content-type"] == "image/png" and png.content[:4] == b"\x89PNG"
    jpg = _preview(c, pid, pg, scale=1, format="jpeg", quality=80)
    assert jpg.headers["content-type"] == "image/jpeg" and jpg.content[:2] == b"\xff\xd8"
    img = Image.open(io.BytesIO(jpg.content))
    assert img.size == (600, 900)
    r, g, b = img.convert("RGB").getpixel((300, 450))
    assert r > 150 and g < 80        # the red panel image is drawn
    assert _preview(c, pid, pg, format="gif").status_code == 400


def test_preview_etag_cache_headers_and_bytes_cache(env, monkeypatch):
    c, store = env
    from backend.api.agent import output
    pid, pg, _ = _project_with_image(c, store)
    calls = []
    real = output._render_preview
    monkeypatch.setattr(output, "_render_preview",
                        lambda *a, **k: calls.append(1) or real(*a, **k))

    first = _preview(c, pid, pg, scale=1, format="jpeg")
    assert first.headers["cache-control"] == "private, no-cache"
    etag = first.headers["etag"]
    again = _preview(c, pid, pg, scale=1, format="jpeg")
    assert again.content == first.content and len(calls) == 1      # from the cache
    not_mod = c.get(f"/api/agent/projects/{pid}/pages/{pg}/preview.png",
                    params={"scale": 1, "format": "jpeg"}, headers={"If-None-Match": etag})
    assert not_mod.status_code == 304 and len(calls) == 1
    versioned = _preview(c, pid, pg, scale=1, format="jpeg", v="2026")
    assert versioned.headers["cache-control"] == "private, max-age=86400"

    # an edit is a new key: rendered again, new ETag
    page = c.get(f"/api/agent/projects/{pid}/pages/{pg}").json()["page"]
    el = page["elements"][0]
    c.patch(f"/api/agent/projects/{pid}/pages/{pg}/elements/{el['id']}", json={"rotation": 5})
    edited = _preview(c, pid, pg, scale=1, format="jpeg")
    assert edited.headers["etag"] != etag and len(calls) == 2

    # a change in data/fonts (a new or replaced lettering font) is a new key too
    from backend.render import fonts
    monkeypatch.setattr(fonts, "_USER_FONT_DIR", tmp_fonts := (store.root.parent / "fonts"))
    tmp_fonts.mkdir()
    before = _preview(c, pid, pg, scale=1, format="jpeg").headers["etag"]
    (tmp_fonts / "notes.txt").write_text("any change in data/fonts")
    assert _preview(c, pid, pg, scale=1, format="jpeg").headers["etag"] != before


def test_shared_decode_follows_file_changes(env):
    c, store = env
    from backend.render.resolve import cached_resolver, decoded_cache
    decoded_cache.clear()
    pid, pg, url = _project_with_image(c, store)
    resolve = cached_resolver(store)
    a = resolve(url)
    assert resolve(url) is a                                         # decoded once
    path = store.path_for(url.rsplit("/", 1)[1])
    path.write_bytes(_png_bytes((10, 200, 10)))
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    b = resolve(url)
    assert b is not a and b.convert("RGB").getpixel((1, 1))[1] > 150  # the new file
    path.unlink()
    assert resolve(url) is None                                       # gone: not served from cache


# --- bulk page replace ------------------------------------------------------

def _tpl(name):
    return {"template": {"kind": "builtin", "id": "photo-full"}, "name": name,
            "panel_ids": ["panel_1"], "bubbles": {"mode": "none"}}


def test_replace_pages_adds_and_removes_in_one_save(env):
    c, store = env
    from backend.storage.manager import storage
    pid, old, _ = _project_with_image(c, store)
    keep = c.post(f"/api/agent/projects/{pid}/pages", json=_tpl("keep")).json()["page"]["id"]
    v0 = storage.load_project(pid)["version"]
    r = c.post(f"/api/agent/projects/{pid}/pages/replace",
               json={"add": [_tpl("n1"), _tpl("n2")], "remove": [old, "missing"]})
    assert r.status_code == 200, r.text
    out = r.json()
    new_ids = [a["page"]["id"] for a in out["added"]]
    assert out["removed"] == 1 and out["page_ids"] == [keep, *new_ids]
    p = storage.load_project(pid)
    assert p["version"] == v0 + 1
    assert [(q["id"], q["order"]) for q in p["composerPages"]] == [
        (keep, 0), (new_ids[0], 1), (new_ids[1], 2)]
    assert [q["name"] for q in p["composerPages"]] == ["keep", "n1", "n2"]


def test_replace_pages_is_all_or_nothing(env):
    c, store = env
    from backend.storage.manager import storage
    pid, old, _ = _project_with_image(c, store)
    before = storage.load_project(pid)
    bad = {"template": {"kind": "builtin", "id": "no-such-template"}}
    r = c.post(f"/api/agent/projects/{pid}/pages/replace",
               json={"add": [_tpl("ok"), bad], "remove": [old]})
    assert r.status_code == 400 and "add[1]" in r.json()["detail"]
    after = storage.load_project(pid)
    assert after["version"] == before["version"]
    assert [q["id"] for q in after["composerPages"]] == [old]


# --- bulk asset lookup ------------------------------------------------------

def test_asset_lookup(env):
    c, store = env
    _, _, url = _project_with_image(c, store)
    aid = url.rsplit("/", 1)[1]
    r = c.post("/api/agent/assets/lookup", json={"ids": [aid, "nope"]})
    assert r.status_code == 200
    got = r.json()["assets"]
    single = c.get(f"/api/agent/assets/{aid}").json()
    assert got[aid] == single and got["nope"] is None


# --- Comics run poll --------------------------------------------------------

def test_run_poll_project_id_follows_automanga_json(tmp_path, monkeypatch):
    from backend.api import comics
    out = tmp_path / "out" / "demo"
    out.mkdir(parents=True)
    monkeypatch.setattr(comics, "_out_dir",
                        lambda name, uncut=False: tmp_path / "out" / (name + ("-uncut" if uncut else "")))
    assert comics._project_id("demo") is None
    f = out / "automanga.json"
    f.write_text('{"project_id": "abc"}')
    assert comics._project_id("demo") == "abc"
    f.write_text('{"project_id": "abcd"}')       # size changes: re-read
    assert comics._project_id("demo") == "abcd"
