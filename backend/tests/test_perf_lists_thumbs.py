"""Payload and caching: project list summaries, grid thumbnails, static cache
headers, gzip, partial composer-pages saves and the shared SwarmUI client."""
import asyncio
import io
import json
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from PIL import Image  # noqa: E402

from backend.tests.test_e2e_agent import client  # noqa: E402,F401


def _png(w, h, mode="RGB", color=(200, 30, 30)):
    buf = io.BytesIO()
    Image.new(mode, (w, h), color).save(buf, "PNG")
    return buf.getvalue()


def _asset(client, data, kind="panel"):
    r = client.post("/api/assets/file", files={"file": ("x.png", data, "image/png")},
                    data={"kind": kind})
    assert r.status_code == 200, r.text
    return r.json()["url"]


# ---------------------------------------------------------------------------
# project list summaries
# ---------------------------------------------------------------------------

def test_project_list_is_summaries(client):
    url = _asset(client, _png(64, 96))
    pid = client.post("/api/agent/projects", json={"name": "Sum"}).json()["project"]["id"]
    client.put(f"/api/agent/projects/{pid}/panels", json={"panels": [
        {"scene": "a", "dialogue": "x" * 5000}, {"scene": "b"}]})
    client.put(f"/api/agent/projects/{pid}/settings", json={"contentRating": "mature"})
    r = client.put(f"/api/projects/{pid}/composer-pages", json={"pages": [
        {"id": "pg1", "name": "one", "elements": [
            {"id": "t", "type": "text", "content": "hi"},
            {"id": "e", "type": "image", "src": url}]},
        {"id": "pg2", "name": "two", "elements": []}]})
    assert r.status_code == 200

    rows = client.get("/api/projects/").json()["projects"]
    row = next(p for p in rows if p["id"] == pid)
    assert set(row) == {"id", "name", "createdAt", "updatedAt", "contentRating",
                        "comicScript", "pageCount", "panelCount", "cover", "settings"}
    assert row["name"] == "Sum" and row["pageCount"] == 2 and row["panelCount"] == 2
    assert row["contentRating"] == "mature" and row["cover"] == url
    assert row["comicScript"] is None
    assert row["settings"] == {"contentRating": "mature"}
    assert "x" * 100 not in json.dumps(rows)        # no panels in the list
    # the old covers route keeps working
    assert client.get("/api/projects/covers").json()["covers"][pid] == url


def test_project_list_carries_comic_script_mark(client):
    """automanga.js findProject reads settings.comicScript from this list."""
    pid = client.post("/api/agent/projects", json={"name": "C"}).json()["project"]["id"]
    r = client.post("/api/projects/save", json={"id": pid, "name": "C",
                                                "settings": {"comicScript": "rooftop", "style": "x" * 500}})
    assert r.status_code == 200
    row = next(p for p in client.get("/api/projects/").json()["projects"] if p["id"] == pid)
    assert row["comicScript"] == "rooftop"
    assert row["settings"] == {"comicScript": "rooftop"}     # not the whole settings


def test_project_list_rating_unset_is_empty(client):
    pid = client.post("/api/agent/projects", json={"name": "N"}).json()["project"]["id"]
    row = next(p for p in client.get("/api/projects/").json()["projects"] if p["id"] == pid)
    assert row["contentRating"] == "" and row["cover"] is None and row["pageCount"] == 0


# ---------------------------------------------------------------------------
# thumbnails
# ---------------------------------------------------------------------------

def test_asset_thumb_webp_cached_and_not_upscaled(client):
    from backend.storage import asset_store as astore_mod
    url = _asset(client, _png(1024, 1536))
    r = client.get(url + "?w=256")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/webp"
    assert "immutable" in r.headers["cache-control"]
    im = Image.open(io.BytesIO(r.content))
    assert im.format == "WEBP" and im.size == (256, 384)
    aid = url.rsplit("/", 1)[-1]
    thumb = astore_mod.asset_store.root / "thumbs" / f"{aid}_256.webp"
    assert thumb.is_file()
    mtime = thumb.stat().st_mtime_ns
    assert client.get(url + "?w=256").content == r.content
    assert thumb.stat().st_mtime_ns == mtime           # made once

    small = _asset(client, _png(100, 50))
    im = Image.open(io.BytesIO(client.get(small + "?w=512").content))
    assert im.size == (100, 50)                         # never upscaled

    # the full image is unchanged
    full = client.get(url)
    assert full.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(full.content)).size == (1024, 1536)


def test_asset_thumb_keeps_alpha(client):
    url = _asset(client, _png(600, 600, "RGBA", (10, 20, 30, 0)))
    im = Image.open(io.BytesIO(client.get(url + "?w=128").content))
    assert im.mode == "RGBA" and im.size == (128, 128)
    assert im.getpixel((5, 5))[3] == 0


@pytest.mark.parametrize("w", [0, 64, 300, 1024, -1])
def test_asset_thumb_rejects_other_widths(client, w):
    url = _asset(client, _png(10, 10))
    assert client.get(f"{url}?w={w}").status_code == 400


def test_asset_thumb_missing_asset_404(client):
    assert client.get("/api/assets/file/deadbeef?w=256").status_code == 404


def test_archive_thumb_and_cache(client, tmp_path, monkeypatch):
    import base64
    import backend.api.archive as arch
    d = tmp_path / "archive"
    d.mkdir()
    monkeypatch.setattr(arch, "ARCHIVE_DIR", d)
    monkeypatch.setattr(arch, "METADATA_FILE", d / "metadata.json")
    monkeypatch.setattr(arch, "ARCHIVE_ROOT", d.resolve())
    data_url = "data:image/png;base64," + base64.b64encode(_png(800, 1200)).decode()
    r = client.post("/api/archive/images", json={"source_data": data_url, "name": "a"})
    assert r.status_code == 200, r.text
    iid = r.json()["image"]["id"] if "image" in r.json() else r.json()["id"]
    serve = f"/api/archive/images/{iid}/serve"
    full = client.get(serve)
    assert full.status_code == 200 and "immutable" in full.headers["cache-control"]
    assert full.headers["cache-control"].startswith("private")
    t = client.get(serve + "?w=512")
    assert t.headers["content-type"] == "image/webp"
    assert Image.open(io.BytesIO(t.content)).size == (512, 768)
    assert client.get(serve + "?w=100").status_code == 400
    thumb = tmp_path / "assets" / "thumbs" / f"archive-{iid}_512.webp"
    assert thumb.is_file()
    assert client.delete(f"/api/archive/images/{iid}").status_code == 200
    assert not thumb.exists()


def test_orphan_cleanup_spares_thumbs_and_prunes_stale(tmp_path, monkeypatch):
    import os
    import backend.main as main_mod
    from backend.storage import asset_store as astore_mod
    store = astore_mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json")
    monkeypatch.setattr(astore_mod, "asset_store", store)
    (tmp_path / "projects").mkdir()
    monkeypatch.setattr(main_mod, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(main_mod, "ASSETS_DIR", tmp_path / "assets")
    kept = store.save_bytes(_png(4, 4), kind="panel")["asset_id"]
    thumbs = tmp_path / "assets" / "thumbs"
    thumbs.mkdir()
    live = thumbs / f"{kept}_256.webp"
    gone = thumbs / "0123abcd_256.webp"
    archive = thumbs / "archive-x1_256.webp"
    for f in (live, gone, archive):
        f.write_bytes(b"x")
        os.utime(f, (0, 0))                    # older than the grace period
    main_mod._cleanup_orphan_assets()
    assert live.exists() and archive.exists()   # never counted as orphan assets
    assert not gone.exists()                    # its asset is gone


# ---------------------------------------------------------------------------
# static files and gzip
# ---------------------------------------------------------------------------

@pytest.fixture
def dist(tmp_path, monkeypatch):
    """A fake frontend/dist with index.html and one hashed asset."""
    import backend.main as main_mod
    from starlette.routing import Mount
    d = tmp_path / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<!doctype html><title>x</title>" + " " * 2000)
    (d / "assets" / "index-abc123.js").write_text("console.log('x');" * 200)
    monkeypatch.setattr(main_mod, "frontend_dir", d)
    monkeypatch.setattr(main_mod, "frontend_root", d.resolve())
    routes = main_mod.app.router.routes
    mount = Mount("/assets", app=main_mod.HashedStaticFiles(directory=str(d / "assets")),
                  name="assets-test")
    routes.insert(0, mount)
    yield d
    routes.remove(mount)


def test_hashed_assets_immutable_index_no_cache(client, dist):
    r = client.get("/assets/index-abc123.js")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    for path in ("/", "/composer", "/index.html"):
        r = client.get(path)
        assert r.status_code == 200 and r.headers["cache-control"] == "no-cache", path


def test_gzip_json_and_js_not_images(client, dist):
    for i in range(3):
        client.post("/api/agent/projects", json={"name": f"P{i} " + "y" * 400})
    r = client.get("/api/projects/", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip"
    assert r.json()["projects"]                      # still valid JSON
    r = client.get("/assets/index-abc123.js", headers={"Accept-Encoding": "gzip"})
    assert r.headers.get("content-encoding") == "gzip"
    # small bodies and images go out as they are
    assert "content-encoding" not in client.get(
        "/api/health", headers={"Accept-Encoding": "gzip"}).headers
    url = _asset(client, _png(300, 300))
    for q in ("", "?w=128"):
        r = client.get(url + q, headers={"Accept-Encoding": "gzip"})
        assert "content-encoding" not in r.headers, q


def test_gzip_keeps_auth_gate(client, monkeypatch):
    """Remote callers still get the gate's 401 (compressed or not)."""
    from fastapi.testclient import TestClient
    from backend.main import app
    from backend.core import auth as auth_core
    monkeypatch.setattr(auth_core, "load_auth", lambda: {"secret": "x" * 64, "version": 1})
    remote = TestClient(app, base_url="http://127.0.0.1", client=("10.9.9.9", 4000))
    r = remote.get("/api/projects/", headers={"Accept-Encoding": "gzip"})
    assert r.status_code == 401 and r.json()["detail"] == "authentication required"


# ---------------------------------------------------------------------------
# partial composer-pages
# ---------------------------------------------------------------------------

def _pages(*ids):
    return [{"id": i, "name": i, "elements": []} for i in ids]


def test_partial_composer_pages(client):
    from backend.storage.manager import pages_base
    pid = client.post("/api/agent/projects", json={"name": "cp"}).json()["project"]["id"]
    base = client.put(f"/api/projects/{pid}/composer-pages",
                      json={"pages": _pages("a", "b", "c")}).json()["base"]

    # change b, add d, delete a, reorder
    changed = [{"id": "b", "name": "B!", "elements": []}, {"id": "d", "name": "d", "elements": []}]
    r = client.put(f"/api/projects/{pid}/composer-pages",
                   json={"changed": changed, "order": ["c", "b", "d"], "base": base})
    assert r.status_code == 200, r.text
    loaded = client.get(f"/api/projects/load/{pid}").json()
    pages = loaded["project"]["composerPages"]
    assert [p["id"] for p in pages] == ["c", "b", "d"]
    assert pages[1]["name"] == "B!"
    # the returned base is the base of the whole stored list
    assert r.json()["base"] == loaded["pagesBase"] == pages_base(loaded["project"])

    # a stale base is still a 409, nothing written
    r2 = client.put(f"/api/projects/{pid}/composer-pages",
                    json={"changed": [], "order": ["c"], "base": base})
    assert r2.status_code == 409 and r2.json()["base"] == r.json()["base"]
    assert len(client.get(f"/api/projects/load/{pid}").json()["project"]["composerPages"]) == 3

    # an order naming a page the server does not have: conflict
    r3 = client.put(f"/api/projects/{pid}/composer-pages",
                    json={"changed": [], "order": ["c", "zz"], "base": r.json()["base"]})
    assert r3.status_code == 409


@pytest.mark.parametrize("body", [
    {"base": None},                                             # neither form
    {"pages": [], "order": []},                                 # both forms
    {"changed": [{"id": "x"}], "order": ["y"]},                 # changed page not in order
    {"changed": [{"name": "no id"}], "order": []},
    {"changed": [], "order": ["a", "a"]},                       # duplicates
])
def test_partial_composer_pages_bad_requests(client, body):
    pid = client.post("/api/agent/projects", json={"name": "cp"}).json()["project"]["id"]
    client.put(f"/api/projects/{pid}/composer-pages", json={"pages": _pages("a")})
    assert client.put(f"/api/projects/{pid}/composer-pages", json=body).status_code == 400


def test_partial_composer_pages_sanitizes_changed(client):
    pid = client.post("/api/agent/projects", json={"name": "cp"}).json()["project"]["id"]
    base = client.put(f"/api/projects/{pid}/composer-pages",
                      json={"pages": _pages("a")}).json()["base"]
    page = {"id": "a", "name": "a", "elements": [
        {"id": "b1", "type": "bubble", "text": "x", "tailTip": {"x": 99, "y": -99}}]}
    r = client.put(f"/api/projects/{pid}/composer-pages",
                   json={"changed": [page], "order": ["a"], "base": base})
    assert r.status_code == 200
    tip = client.get(f"/api/projects/load/{pid}").json()["project"]["composerPages"][0][
        "elements"][0]["tailTip"]
    assert -2 <= tip["x"] <= 3 and -2 <= tip["y"] <= 3


# ---------------------------------------------------------------------------
# shared SwarmUI client
# ---------------------------------------------------------------------------

def test_swarmui_client_reuses_one_http_client(monkeypatch):
    import backend.core.swarmui_client as sc
    made, timeouts = [], []

    class Resp:
        status_code = 200

        def json(self):
            return {"session_id": "s", "files": []}

    class FakeClient:
        def __init__(self, *a, **k):
            made.append(self)
            self.is_closed = False

        async def post(self, url, json=None, timeout=None):
            timeouts.append(timeout)
            return Resp()

        async def aclose(self):
            self.is_closed = True

    monkeypatch.setattr(sc.httpx, "AsyncClient", FakeClient)
    c = sc.SwarmUIClient()

    async def run():
        await c.check_connection()
        await c.list_models()
        await c.get_session("http://10.0.0.5:7801")     # another server: its own pool
        await c.aclose()

    asyncio.run(run())
    assert len(made) == 2
    assert timeouts == [10.0, 30.0, 10.0]              # per-call timeouts kept
    assert all(m.is_closed for m in made)


def test_swarmui_evicted_client_closes_after_its_request(monkeypatch):
    """A client pushed out of the pool mid-request is closed only when that
    request ends (a long generation on an override address survives)."""
    import backend.core.swarmui_client as sc
    made = {}

    class FakeClient:
        def __init__(self, *a, **k):
            self.is_closed = False

        async def aclose(self):
            self.is_closed = True

    monkeypatch.setattr(sc.httpx, "AsyncClient", FakeClient)
    c = sc.SwarmUIClient()

    async def run():
        async with c._http("http://10.0.0.1:1") as busy:
            made["busy"] = busy
            for i in range(2, 2 + sc.MAX_HTTP_CLIENTS + 1):   # evicts 10.0.0.1
                async with c._http(f"http://10.0.0.{i}:1"):
                    pass
            assert "http://10.0.0.1:1" not in c._http_clients
            assert not busy.is_closed                 # still in use
        assert busy.is_closed                         # closed by its last user
        await c.aclose()

    asyncio.run(run())

