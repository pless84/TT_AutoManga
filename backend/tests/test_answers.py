"""Faces and speakers found are kept through restarts."""
import io
import json
import sqlite3
import threading
import types

import httpx
import pytest
from PIL import Image

from backend import answers, faces, speakers
from backend.core.config import settings

LEFT, RIGHT = (0.1, 0.4, 0.3, 0.6), (0.7, 0.4, 0.9, 0.6)


def test_kept_by_kind_and_question():
    assert answers.get("faces", ["a", 1]) is None and not answers.PATH.exists()
    answers.put("faces", ["a", 1], {"x": [0.1, 2]})
    assert answers.get("faces", ("a", 1)) == {"x": [0.1, 2]}
    assert answers.get("faces", ["a", 2]) is None and answers.get("people", ["a", 1]) is None
    answers.put("faces", ["a", 1], {})
    assert answers.get("faces", ["a", 1]) == {}


def test_bounded(monkeypatch):
    monkeypatch.setattr(answers, "MAX_ROWS", 5)
    monkeypatch.setattr(answers, "PRUNE_EVERY", 2)
    for n in range(20):
        answers.put("faces", n, n)
    with sqlite3.connect(answers.PATH) as db:
        assert db.execute("SELECT COUNT(*) FROM answers").fetchone()[0] <= 6
    assert answers.get("faces", 19) == 19 and answers.get("faces", 0) is None
    answers.put("faces", "long", "x" * answers.MAX_BYTES)
    assert answers.get("faces", "long") is None


def test_a_damaged_file_is_started_anew():
    answers.PATH.write_bytes(b"not a database" * 100)
    assert answers.get("faces", 1) is None
    answers.put("faces", 1, 2)
    assert answers.get("faces", 1) == 2


def _damage(old, new):
    blob = answers.PATH.read_bytes()
    assert old in blob
    answers.PATH.write_bytes(blob.replace(old, new))


def test_an_altered_answer_never_comes_back():
    answers.put("faces", 1, {"ann": 1})
    answers.put("faces", 2, 22)
    _damage(b'{"ann": 1}', b'{"ann": 0}')       # one bit
    assert answers.get("faces", 1) is None      # and the file is started anew
    assert not answers.PATH.exists()
    answers.put("faces", 1, {"ann": 1})
    assert answers.get("faces", 1) == {"ann": 1} and answers.get("faces", 2) is None


def test_another_questions_answer_never_comes_back():
    answers.put("faces", 1, 11)
    answers.put("faces", 2, 22)
    with sqlite3.connect(answers.PATH) as db:
        db.execute("UPDATE answers SET answer = (SELECT answer FROM answers WHERE key = ?)",
                   (answers._hash("faces", 2),))
    assert answers.get("faces", 1) is None


@pytest.mark.parametrize("old, new", [
    (b"SQLite format 3\x00\x10\x00\x01\x01", b"SQLite format 3\x00\x10\x00\x03\x01"),      # "readonly"
    (b"SQLite format 3\x00\x10\x00\x01\x01", b"SQLite format 3\x00\x10\x00\x01\x03"),
    (b"answer TEXT", b"answe\xff TEXT"),                                                      # undecodable message
    (b"answer TEXT", b"onswer TEXT"),
    (b"CREATE TABLE answers", b"CREATE TABLE onswers"),
])
@pytest.mark.parametrize("first", ["get", "put"])
def test_any_damage_is_started_anew(old, new, first):
    answers.put("faces", 1, 11)
    _damage(old, new)
    if first == "get":          # a file that only can't be written still reads right
        assert answers.get("faces", 1) in (None, 11)
    answers.put("faces", 2, 22)                 # kept at once, not a minute later
    assert answers.get("faces", 2) == 22


def test_old_journals_go_with_a_damaged_file():
    answers.PATH.write_bytes(b"not a database" * 100)
    journals = [answers.PATH.with_name(answers.PATH.name + end) for end in ("-journal", "-wal", "-shm")]
    for journal in journals:
        journal.write_bytes(b"old")
    assert answers.get("faces", 1) is None
    assert not answers.PATH.exists() and not any(j.exists() for j in journals)


@pytest.mark.parametrize("message", ["database is locked", "unable to open database file", "disk I/O error",
                                     "database or disk is full"])
def test_a_sound_file_is_kept(monkeypatch, message):
    answers.put("faces", 1, 11)

    def fail():
        raise sqlite3.OperationalError(message)
    with monkeypatch.context() as m:
        m.setattr(answers, "_open", fail)
        assert answers.get("faces", 1) is None
        answers.put("faces", 2, 22)
    monkeypatch.setattr(answers, "_failed_at", None)
    assert answers.get("faces", 1) == 11


def test_a_write_protected_file_is_kept(monkeypatch):
    answers.put("faces", 1, 11)
    answers.PATH.chmod(0o444)
    try:
        answers.put("faces", 2, 22)
        monkeypatch.setattr(answers, "_failed_at", None)
        assert answers.get("faces", 1) == 11
    finally:
        answers.PATH.chmod(0o644)


def test_a_file_already_started_anew_is_kept():
    answers.put("faces", 1, 11)
    assert answers._broke(answers._Damaged("seen in the file before"), (0, 0))
    assert answers.get("faces", 1) == 11


def test_an_unusable_place_is_left_alone(monkeypatch, tmp_path):
    (tmp_path / "file").write_text("x")
    monkeypatch.setattr(answers, "PATH", tmp_path / "file" / "recognition.db")
    answers.put("faces", 1, 2)
    assert answers.get("faces", 1) is None
    monkeypatch.setattr(answers, "PATH", tmp_path)          # a folder
    monkeypatch.setattr(answers, "_failed_at", None)
    answers.put("faces", 1, 2)
    assert answers.get("faces", 1) is None and tmp_path.is_dir()


def test_odd_values_never_raise():
    answers.put("faces", object(), 1)
    answers.put("faces", 1, object())
    assert answers.get("faces", object()) is None


def test_many_threads():
    def work(i):
        for n in range(20):
            answers.put("faces", [i, n], n)
    threads = [threading.Thread(target=work, args=(i,)) for i in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    got = [answers.get("faces", [i, n]) for i in range(4) for n in range(20)]
    assert got == list(range(20)) * 4


# --- restarts -----------------------------------------------------------------

def _restart():
    faces._cache.clear()
    speakers._cache.clear()


@pytest.fixture
def picture(monkeypatch, tmp_path):
    from backend.storage import asset_store as mod
    store = mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json")
    monkeypatch.setattr(mod, "asset_store", store)
    buf = io.BytesIO()
    Image.new("RGB", (100, 80)).save(buf, "PNG")
    url = store.url_for(store.save_bytes(buf.getvalue(), kind="panel")["asset_id"])
    _restart()
    yield types.SimpleNamespace(url=url, path=store.path_for(url.rsplit("/", 1)[1]))
    _restart()


@pytest.fixture
def detector(monkeypatch):
    runs = []
    state = types.SimpleNamespace(runs=runs, stamp=("m", 1, 1), found=faces.Faces(100, 80, [LEFT, RIGHT]), session=object())
    monkeypatch.setattr(faces, "_model_stamp", lambda: state.stamp)
    monkeypatch.setattr(faces, "_load", lambda stamp: state.session)

    def detect(session, img):
        runs.append(1)
        return state.found
    monkeypatch.setattr(faces, "_detect", detect)
    return state


def test_faces_survive_a_restart(picture, detector):
    first = faces.faces_of(picture.url)
    _restart()
    again = faces.known_faces(picture.url)          # also where nothing may be detected
    assert again == first and isinstance(again, faces.Faces) and isinstance(again.boxes[0], tuple)
    assert faces.faces_of(picture.url) == first and len(detector.runs) == 1


def test_no_faces_is_an_answer_too(picture, detector):
    detector.found = faces.Faces(100, 80, [])
    faces.faces_of(picture.url)
    _restart()
    assert faces.faces_of(picture.url) == detector.found and len(detector.runs) == 1


def test_a_changed_picture_model_or_detection_is_looked_at_again(picture, detector, monkeypatch):
    faces.faces_of(picture.url)
    picture.path.write_bytes(picture.path.read_bytes() + b"x")
    _restart()
    faces.faces_of(picture.url)
    detector.stamp = ("m", 2, 1)
    _restart()
    faces.faces_of(picture.url)
    monkeypatch.setattr(faces, "DETECTION", 99)
    _restart()
    faces.faces_of(picture.url)
    assert len(detector.runs) == 4


def test_a_failure_is_not_kept(picture, detector):
    detector.session = None
    assert faces.faces_of(picture.url) is None
    _restart()
    detector.session = object()
    assert faces.faces_of(picture.url) == detector.found


def test_a_spoilt_answer_is_ignored(picture, detector):
    faces.faces_of(picture.url)
    for bad in ('"x"', "[1, 2]", "[1, 2, [[1, 2]]]", '[1, 2, [["a", 1, 1, 1]]]', "{"):
        with sqlite3.connect(answers.PATH) as db:
            db.execute("UPDATE answers SET answer = ?", (bad,))
        _restart()
        assert faces.faces_of(picture.url) == detector.found


@pytest.fixture
def model(monkeypatch):
    state = types.SimpleNamespace(calls=[], reply='{"Ann": 2, "Bob": 1}', code=200)
    monkeypatch.setattr(settings.api, "visionModel", "vis")
    monkeypatch.setattr(settings.api, "endpoint", "http://user:PASSWD@llm/v1")
    monkeypatch.setattr(settings.api, "api_key", "sk-SECRET")
    monkeypatch.setattr(speakers, "_failed_at", None)

    def handle(request):
        state.calls.append(json.loads(request.content))
        return httpx.Response(state.code, json={"choices": [{"message": {"content": state.reply}}]})
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handle)))
    return state


FOUND = faces.Faces(100, 80, [LEFT, RIGHT])


def _ask(picture, block="SECRETLOOK red hair", ask=True):
    return speakers.faces_by_name({"settings": {"characters": [{"name": "Ann", "prompt_block": block}]}},
                                  {"characters": ["Ann", "Bob"], "image": picture.url}, FOUND, ask=ask)


def test_speakers_survive_a_restart(picture, model):
    first = _ask(picture)
    _restart()
    assert _ask(picture, ask=False) == first == {"ann": 1, "bob": 0}
    assert _ask(picture) == first and len(model.calls) == 1
    _restart()
    _ask(picture, block="blue hair")                # another description: asked again
    assert len(model.calls) == 2
    blob = answers.PATH.read_bytes()
    for secret in (b"SECRETLOOK", b"PASSWD", b"sk-SECRET"):
        assert secret not in blob


def test_nobody_is_kept_but_unreadable_or_failed_answers_are_not(picture, model, monkeypatch):
    model.reply = "hm"
    assert _ask(picture) is None
    _restart()
    model.code = 500
    assert _ask(picture) is None
    monkeypatch.setattr(speakers, "_failed_at", None)
    _restart()
    model.code, model.reply = 200, '{"Ann": 0, "Bob": 0}'
    assert _ask(picture) is None
    _restart()
    assert _ask(picture) is None and len(model.calls) == 3


def test_a_spoilt_speaker_answer_is_asked_again(picture, model):
    _ask(picture)
    for n, bad in enumerate(('{"ann": 7}', '{"cat": 0}', '{"ann": true}', "[]", "1"), 2):
        with sqlite3.connect(answers.PATH) as db:
            db.execute("UPDATE answers SET answer = ?", (bad,))
        _restart()
        assert _ask(picture) == {"ann": 1, "bob": 0} and len(model.calls) == n


def test_a_changed_question_is_asked_again(picture, model, monkeypatch):
    _ask(picture)
    monkeypatch.setattr(speakers, "QUESTION", 99)
    _restart()
    _ask(picture)
    assert len(model.calls) == 2
