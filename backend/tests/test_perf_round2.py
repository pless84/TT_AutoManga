"""Second optimisation round: the training log is read incrementally and the
trainer polled at most every POLL_INTERVAL, Comics PNGs carry cache headers,
an export decodes each picture once, a project save writes the asset index
once, and characters.json is parsed only when it changes.

Run: python -m pytest backend/tests/test_perf_round2.py -q
"""
import base64
import io
import json
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from fastapi.testclient import TestClient  # noqa: E402

import backend.api.characters as chars_mod  # noqa: E402
import backend.api.comics as cm  # noqa: E402
import backend.api.training as tapi  # noqa: E402
from backend import training as tr  # noqa: E402
from backend.main import app  # noqa: E402
from backend.render import export_service  # noqa: E402
from backend.render.resolve import memo_resolver  # noqa: E402
from backend.storage import asset_store as asset_store_mod  # noqa: E402
from backend.storage import manager as manager_mod  # noqa: E402


def _client():
    return TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))


def _png(color=(200, 50, 50), size=(40, 60)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# training: log tail + poll throttle
# ---------------------------------------------------------------------------

@pytest.fixture
def job_log(tmp_path, monkeypatch):
    log = tmp_path / "training_job.log"
    monkeypatch.setattr(tapi, "JOB_LOG", log)
    monkeypatch.setattr(tapi, "_log_tail", tapi._LogTail())
    return log


def _snap(since=0):
    return tapi._snapshot({"id": "j", "phase": "running"}, since)


def test_log_tail_matches_a_full_read_and_reads_only_new_bytes(job_log, monkeypatch):
    assert _snap()["lines"] == [] and _snap()["partial"] == ""

    chunks = [
        b"loading model\n",
        b"caching latents\nsf_x:  1%| | 15/1500 [00:01<",       # bar without newline yet
        b"\rsf_x:  2%| | 30/1500 [00:02<01:00]\rsf_x:  3%| | 45/1500 [00:03<01:00]\n",
        "naïve ünïcode line\n".encode() + b"\n\n",
        b"tail without newline",
    ]
    reads = []
    real_open = open

    def counting_open(path, mode="r", *a, **k):
        f = real_open(path, mode, *a, **k)
        if Path(path) == job_log and "b" in mode:
            real_read = f.read
            f.read = lambda *ra: (lambda d: reads.append(len(d)) or d)(real_read(*ra))
        return f

    monkeypatch.setattr("builtins.open", counting_open)
    written = b""
    for chunk in chunks:
        with real_open(job_log, "ab") as f:
            f.write(chunk)
        written += chunk
        reads.clear()
        snap = _snap()
        want_lines, want_partial = tr.log_lines(written.decode("utf-8", errors="replace"))
        assert snap["lines"] == want_lines
        assert snap["partial"] == want_partial
        assert snap["next"] == len(want_lines)
        # only what follows the last complete line is read again
        complete = written[:written.rfind(b"\n") + 1] if b"\n" in written else b""
        prev_complete = (written[:-len(chunk)])
        prev_complete = prev_complete[:prev_complete.rfind(b"\n") + 1] if b"\n" in prev_complete else b""
        assert sum(reads) == len(written) - len(prev_complete)
        assert tapi._log_tail.scanned == len(complete)

    reads.clear()
    _snap()
    assert sum(reads) == 0 or sum(reads) == len(b"tail without newline")   # nothing new: at most the tail

    # since: only newer lines
    total = _snap()["next"]
    assert _snap(total - 1)["lines"] == _snap()["lines"][-1:]


def test_log_tail_starts_over_for_a_new_log(job_log):
    job_log.write_bytes(b"old 1\nold 2\n")
    assert _snap()["lines"] == ["old 1", "old 2"]
    job_log.unlink()                       # a new job deletes the mirror
    assert _snap()["lines"] == []
    job_log.write_bytes(b"new\n")
    assert _snap()["lines"] == ["new"]


def test_trainer_is_polled_at_most_every_poll_interval(tmp_path, job_log, monkeypatch):
    monkeypatch.setattr(tapi, "JOB_FILE", tmp_path / "training_job.json")
    monkeypatch.setattr(tapi, "_last_poll", 0.0)
    assert tapi.POLL_INTERVAL == 15.0
    tapi._save_job({"id": "j1", "phase": "running", "pid": 7, "steps": 100, "events": [],
                    "remote": {"log": "/r/log"}})
    calls = []

    class FakeRemote:
        def __init__(self, cfg):
            pass

        def poll(self, pid, log, offset):
            calls.append(offset)
            return None, True, b"step 10/100 [\n"

    monkeypatch.setattr(tr, "Remote", FakeRemote)
    now = [1000.0]
    monkeypatch.setattr(tapi.time, "time", lambda: now[0])
    tapi._poll("j1")
    now[0] += 3
    tapi._poll("j1")                       # the UI's next 3 s GET: no ssh
    now[0] += 11
    tapi._poll("j1")
    assert len(calls) == 1
    now[0] += 1.5                          # 15.5 s after the first
    tapi._poll("j1")
    assert calls == [0, len(b"step 10/100 [\n")]
    assert tapi._load_job()["step"] == 10


# ---------------------------------------------------------------------------
# comics: cache headers on page/panel/variant PNGs
# ---------------------------------------------------------------------------

@pytest.fixture
def comics_repo(tmp_path, monkeypatch):
    root = tmp_path / "Comics"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "a.comic").write_text("title: A\nPAGE 1\nPANEL 1\n", encoding="utf-8")
    out = root / "out" / "a"
    (out / "panels").mkdir(parents=True)
    (out / "variants").mkdir()
    (out / "page_01.png").write_bytes(_png())
    (out / "panels" / "p01-01.png").write_bytes(_png())
    (out / "variants" / "p01-01_seed42.png").write_bytes(_png())
    monkeypatch.setattr(cm, "COMICS_DIR", root)
    return root


@pytest.mark.parametrize("url", [
    "/api/comics/scripts/a/file/page_01.png",
    "/api/comics/scripts/a/panel/p01-01.png",
    "/api/comics/scripts/a/variant/p01-01_seed42.png",
])
def test_comics_pngs_are_immutable_when_versioned(comics_repo, url):
    c = _client()
    r = c.get(url + "?v=1732870000")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"
    for bare in (url, url + "?v=", url + "?v=undefined"):
        r = c.get(bare)
        assert r.status_code == 200
        assert r.headers["cache-control"] == "no-cache", bare


# ---------------------------------------------------------------------------
# render: one decode per picture per export
# ---------------------------------------------------------------------------

def test_memo_resolver_decodes_each_ref_once():
    calls = []

    def resolve(url):
        calls.append(url)
        return Image.open(io.BytesIO(_png())) if url != "missing" else None

    r = memo_resolver(resolve)
    a1, a2 = r("a"), r("a")
    assert a1 is a2 and calls == ["a"]
    assert a1.im is not None                # decoded (Image.open alone is lazy)
    assert r("missing") is None and r("missing") is None
    assert calls == ["a", "missing", "missing"]   # misses are not remembered
    assert memo_resolver(None) is None


def test_memo_resolver_keeps_a_pixel_budget():
    calls = []

    def resolve(url):
        calls.append(url)
        return Image.new("RGB", (10, 10))       # 100 px each

    r = memo_resolver(resolve, max_pixels=250)  # room for two
    r("a"), r("b"), r("a"), r("c")              # c evicts b (a was used last)
    assert calls == ["a", "b", "c"]
    r("a")
    r("b")
    assert calls == ["a", "b", "c", "b"]


def test_export_opens_a_repeated_picture_once():
    calls = []

    def resolve(url):
        calls.append(url)
        return Image.open(io.BytesIO(_png()))

    el = {"id": "e", "type": "image", "src": "/api/assets/file/abc", "x": 0, "y": 0,
          "width": 100, "height": 100, "rotation": 0, "zIndex": 1, "visible": True}
    pages = [{"id": f"p{i}", "width": 60, "height": 90, "elements": [dict(el)]} for i in range(3)]
    out = export_service.export_pages_to_bytes(pages, "zip", 1.0, resolve)
    assert out["zip"] and calls == ["/api/assets/file/abc"]


# ---------------------------------------------------------------------------
# storage: one index.json write per project save
# ---------------------------------------------------------------------------

def test_project_save_writes_the_asset_index_once(tmp_path, monkeypatch):
    store = asset_store_mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json")
    monkeypatch.setattr(asset_store_mod, "asset_store", store)
    monkeypatch.setattr(manager_mod, "PROJECTS_DIR", tmp_path / "projects")
    (tmp_path / "projects").mkdir()
    writes = []
    real = asset_store_mod.atomic_write_json
    monkeypatch.setattr(asset_store_mod, "atomic_write_json",
                        lambda path, data, **kw: writes.append(len(data)) or real(path, data, **kw))

    data_url = "data:image/png;base64," + base64.b64encode(_png()).decode()
    project = {"id": "proj1", "name": "P",
               "panels": [{"id": f"panel_{i}", "scene": "s", "image": data_url} for i in range(3)],
               "composerPages": [{"id": "pg", "elements": [
                   {"id": "e1", "type": "image", "src": data_url, "originalSrc": data_url}]}]}
    saved = manager_mod.StorageManager.save_project(project)

    assert writes == [5]                       # five assets, one write
    refs = [p["image"] for p in saved["panels"]] + [saved["composerPages"][0]["elements"][0]["src"]]
    assert all(r.startswith("/api/assets/file/") for r in refs)
    on_disk = json.loads((tmp_path / "assets" / "index.json").read_text())
    assert set(on_disk) == store.ids() and len(on_disk) == 5
    raw = (tmp_path / "assets" / "index.json").read_text()
    assert "\n" not in raw and ": " not in raw   # compact

    # outside a batch every save still writes at once
    store.save_bytes(_png())
    assert writes == [5, 6]


def test_asset_batch_writes_even_when_the_block_raises(tmp_path):
    store = asset_store_mod.AssetStore(tmp_path / "a", tmp_path / "a" / "index.json")
    with pytest.raises(RuntimeError):
        with store.batch():
            with store.batch():                # nests
                entry = store.save_bytes(_png())
            assert not (tmp_path / "a" / "index.json").exists()
            raise RuntimeError("boom")
    assert entry["asset_id"] in json.loads((tmp_path / "a" / "index.json").read_text())


# ---------------------------------------------------------------------------
# characters.json: parsed once until it changes
# ---------------------------------------------------------------------------

def test_characters_are_parsed_only_when_the_file_changes(tmp_path, monkeypatch):
    f = tmp_path / "characters.json"
    f.write_text(json.dumps([{"id": "c1", "name": "Nova"}]))
    monkeypatch.setattr(chars_mod, "CHARACTERS_FILE", f)
    loads = []
    real = chars_mod.json.load
    monkeypatch.setattr(chars_mod.json, "load", lambda fp: loads.append(1) or real(fp))

    first = chars_mod._load_characters()
    first[0]["name"] = "changed by a caller"
    assert chars_mod._load_characters() == [{"id": "c1", "name": "Nova"}]
    assert len(loads) == 1

    with chars_mod.edit_characters() as cs:     # our own write: no re-parse after it
        cs.append({"id": "c2", "name": "Kim"})
    assert [c["id"] for c in chars_mod._load_characters()] == ["c1", "c2"]
    assert len(loads) == 1                      # the edit read the cache; its write updated it

    f.write_text(json.dumps([{"id": "c9", "name": "Edited by hand"}]))   # outside this process
    st = f.stat()
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    assert chars_mod._load_characters()[0]["id"] == "c9"
    assert len(loads) == 2

    r = _client().get("/api/characters/")
    assert r.status_code == 200 and r.json()[0]["id"] == "c9"
