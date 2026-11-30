"""Auto balloons: tails aimed at the speaker's face, *starred* emphasis."""
import json
import math
import types

import httpx
import pytest
from PIL import Image

from backend import faces, speakers, tail_aim
from backend.assembly import ANYONE, _fitted_size, build_page, has_emphasis, panel_dialogue, parse_dialogue
from backend.core.config import settings

PAGE = {"width": 600, "height": 900}
LEFT, RIGHT = (0.1, 0.45, 0.35, 0.65), (0.65, 0.45, 0.9, 0.65)
BOTH = {"ann": 0, "bob": 1}


def _build(dialogue, boxes=(LEFT, RIGHT), people=BOTH, characters=("Ann", "Bob"), opts=None, reading="ltr"):
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 47, "height": 47}
    found = faces.Faces(282, 423, list(boxes))
    page, _ = build_page(
        {"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"], "reading": reading,
         "bubbles": {"vertical": False, **(opts or {})}},
        {"panels": [{"id": "p", "scene": "s", "image": "x", "dialogue": dialogue, "characters": list(characters)}]},
        lambda src: found, people if callable(people) else lambda *a: people)
    return [e for e in page["elements"] if e["type"] == "bubble"]


def _tip(b):
    return b["x"] + b["tailTip"]["x"] * b["width"], b["y"] + b["tailTip"]["y"] * b["height"]


# --- tails ------------------------------------------------------------------

@pytest.mark.parametrize("who,side", [("Ann", 0), ("Bob", 1)])
def test_the_tail_points_at_the_speaker(who, side):
    (b,) = _build(f"{who}: Oh, no!")
    x, y = _tip(b)
    cx = b["x"] + b["width"] / 2
    target = 2 + 47 * (0.225 if side == 0 else 0.775)
    other = 2 + 47 * (0.775 if side == 0 else 0.225)
    assert abs(cx - target) < abs(cx - other) + 0.1 and abs(x - target) < abs(x - other)
    # outside the balloon, short of the face, inside the panel
    u, v = b["tailTip"]["x"] - 0.5, b["tailTip"]["y"] - 0.5
    assert math.hypot(u, v) * 2 > 1
    face = [2 + 47 * f for f in (LEFT, RIGHT)[side]]
    assert not (face[0] < x < face[2] and face[1] < y < face[3])


def test_two_speakers_get_a_tail_each():
    a, b = _build("Ann: Hi!\nBob: Hello!")
    assert _tip(a)[0] < 2 + 47 / 2 < _tip(b)[0] or _tip(a)[0] < _tip(b)[0]
    assert a["speaker"] == "Ann" and b["speaker"] == "Bob"


def test_unknown_people_change_nothing():
    plain = _build("Ann: Oh, no!", people=None)
    assert "tailTip" not in plain[0] and plain[0]["tailPosition"] in ("top", "bottom")
    off = _build("Ann: Oh, no!", opts={"aimTails": False})
    assert "tailTip" not in off[0]
    assert "tailTip" not in _build("Oh, no!")[0]            # nobody named, two people


def test_a_speaker_out_of_the_picture_gets_no_tail_at_somebody_else():
    (b,) = _build("Bob: Oh, no!", boxes=[LEFT], people={"ann": 0})
    assert "tailTip" not in b and b["tailPosition"] == "left"


def test_an_unnamed_line_is_the_only_characters():
    (b,) = _build("Oh, no!", boxes=[LEFT], people={"ann": 0}, characters=["Ann"])
    assert "tailTip" in b
    (b,) = _build("CAPTION: Later.", boxes=[LEFT], people={"ann": 0}, characters=["Ann"])
    assert "tailTip" not in b


@pytest.mark.parametrize("line", [
    "Bob: Hello! You there?", "Voice (O.S.): Stop! Police!", "CAPTION: Later! Elsewhere…", "旁白：夜深了。很冷。",
    "'Hi there.' the guard says.", "'Hi there.' Bob says.", "The radio says: hello",
    "NARRATION (three weeks later, at night): Rain.", "Bob, offscreen: Hello", "[Narration] Days later.",
    "（旁白）夜深了", 'Radio: "Go! Now!" Static.',
])
def test_somebody_elses_line_is_not_the_only_characters(line):
    for b in _build(line, boxes=[LEFT], people={"ann": 0}, characters=["Ann"]):
        assert "tailTip" not in b


def test_every_balloon_of_a_labelled_line_is_the_speakers():
    assert [w for *_, w in panel_dialogue("Ann: Hi! You ok?\nBob: Yes! Yes!", ["Ann", "Bob"], 9)] \
        == ["Ann", "Ann", "Bob", "Bob"]
    assert [w for *_, w in panel_dialogue("Ann: Hi! Cat: Yo! Ok?", ["Ann", "Bob"], 9)] == ["Ann", None, None]
    assert [w for *_, w in panel_dialogue("Hi! Ok?", ["Ann"], 9)] == [ANYONE, ANYONE]
    assert [w for *_, w in panel_dialogue("*Oh no!* Help!", ["Ann"], 9)] == [ANYONE, ANYONE]
    assert panel_dialogue("Ann: A!\nBob: B!\nAnn: C!\nBob: D!", ["Ann", "Bob"], 3)[2][2] is None


def test_a_failing_lookup_keeps_the_page():
    def boom(*a):
        raise RuntimeError("x")
    assert len(_build("Ann: Oh, no!", people=boom)) == 1


def test_tails_stop_short_of_other_faces_and_balloons():
    el = {"x": 0, "y": 40, "width": 20, "height": 10}
    far, between = (80, 40, 90, 50), (45, 30, 55, 60)
    room = (0, 0, 100, 100)
    assert tail_aim.tail_tip(el, far, [], [], room, PAGE)
    assert tail_aim.tail_tip(el, far, [between], [], room, PAGE) is None
    other = {"x": 40, "y": 35, "width": 20, "height": 20}
    assert tail_aim.tail_tip(el, far, [], [other], room, PAGE) is None


FIRST = {"x": 5, "y": 22, "width": 30, "height": 8, "tailPosition": "bottom"}
SECOND = {"x": 12, "y": 34, "width": 30, "height": 8, "tailPosition": "bottom"}
ANN, BOB = (10, 5, 20, 18), (30, 5, 40, 18)
WIDE = {"x": 2, "y": 22, "width": 46, "height": 8, "tailPosition": "bottom"}


def test_a_blocked_balloon_is_joined_to_its_speakers_other_one():
    els = [dict(WIDE), dict(SECOND)]
    tail_aim.aim(els, [0, 0], {0: ANN, 1: BOB}, (0, 0, 50, 50), PAGE)
    assert "tailTip" in els[0]
    x, y = 12 + 30 * els[1]["tailTip"]["x"], 34 + 8 * els[1]["tailTip"]["y"]
    assert 2 < x < 48 and 28 < y < 30.1        # at the first balloon's lower edge


def test_nobody_is_joined_to_somebody_elses_balloon():
    els = [dict(WIDE), dict(SECOND)]
    tail_aim.aim(els, [1, 0], {0: ANN, 1: BOB}, (0, 0, 50, 50), PAGE)
    assert "tailTip" not in els[1] and els[1]["tailPosition"] == "left"
    # nor past another balloon, nor to one without a tail
    els = [dict(WIDE), dict(SECOND)]
    tail_aim.aim(els, [None, 0], {0: ANN, 1: BOB}, (0, 0, 50, 50), PAGE)
    assert "tailTip" not in els[1]
    between = {"x": 0, "y": 30.5, "width": 60, "height": 3}
    assert tail_aim.join_tip(SECOND, WIDE, [], [between], PAGE) is None


@pytest.mark.parametrize("a,b", [(FIRST, FIRST), (FIRST, dict(FIRST, x=5.5)), (FIRST, dict(SECOND, width=0)),
                                 (FIRST, dict(SECOND, height=float("inf"))), (FIRST, dict(SECOND, y=90))])
def test_balloons_that_cannot_be_joined(a, b):
    assert tail_aim.join_tip(a, b, [], [], PAGE) is None


@pytest.mark.parametrize("face", [(0, 41, 20, 49), (5, 43, 15, 47), (18, 41, 24, 49), (0, 0, 2, 2), (98, 98, 100, 100)])
@pytest.mark.parametrize("w,h", [(20, 10), (0, 10), (3, 2)])
def test_tips_are_always_valid(face, w, h):
    tip = tail_aim.tail_tip({"x": 0, "y": 40, "width": w, "height": h}, face, [], [], (0, 0, 100, 100), PAGE)
    assert tip is None or all(-2 <= v <= 3 for v in tip.values())


def test_a_tip_is_never_in_another_face():
    el = {"x": 20, "y": 20, "width": 30, "height": 10}
    bob = (28, 30.9, 42, 45)
    tip = tail_aim.tail_tip(el, (30, 24, 40, 30.8), [bob], [], (0, 0, 100, 100), PAGE)
    if tip:
        x, y = 20 + 30 * tip["x"], 20 + 10 * tip["y"]
        assert not (bob[0] <= x <= bob[2] and bob[1] <= y <= bob[3])


@pytest.mark.parametrize("page", [{"width": 1, "height": 10 ** 12}, {"width": 600, "height": float("inf")},
                                  {"width": 0, "height": 900}, {"width": -5, "height": 900}])
def test_odd_page_sizes_are_quick(page):
    el = {"x": 0, "y": 0, "width": 20, "height": 1}
    tail_aim.tail_tip(el, (40, 90, 60, 99), [], [], (0, 0, 100, 100), page)


# --- who is who -------------------------------------------------------------

def test_parse():
    names = ["Ann", "Bob"]
    assert speakers.parse('{"Ann": 2, "bob": 1}', names, 2) == {"ann": 1, "bob": 0}
    assert speakers.parse('<think>{"Ann": 9}</think>ok {"Ann": 1, "Bob": 0}', names, 2) == {"ann": 0}
    assert speakers.parse('{"Ann": 1, "Bob": 1}', names, 2) == {}
    assert speakers.parse('{"Ann": 3, "Bob": true}', names, 2) == {}
    assert speakers.parse('{"Ann": "1"}', names, 2) == {}
    for odd in ("", "no", "{", "[1]", '<think>maybe {"Ann": 1, "Bob": 2}? no'):
        assert speakers.parse(odd, names, 2) is None


def _f(*boxes):
    return faces.Faces(100, 100, list(boxes))


def test_one_character_needs_no_model(monkeypatch):
    monkeypatch.setattr(settings.api, "visionModel", "")
    panel = {"characters": ["Ann", "ann "]}
    assert speakers.faces_by_name({}, panel, _f(LEFT)) == {"ann": 0}
    assert speakers.faces_by_name({}, panel, _f((0, 0, .1, .1), (.2, .2, .9, .9))) == {"ann": 1}
    assert speakers.faces_by_name({}, panel, _f(LEFT, RIGHT)) is None
    assert speakers.faces_by_name({}, {"characters": ["Ann", "Bob"]}, _f(LEFT), ask=True) is None
    assert speakers.faces_by_name({}, panel, None) is None
    assert speakers.faces_by_name({}, {"characters": None}, _f(LEFT)) is None


@pytest.fixture
def model(monkeypatch, tmp_path):
    from backend.storage import asset_store as mod
    store = mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json")
    monkeypatch.setattr(mod, "asset_store", store)
    p = tmp_path / "a.png"
    Image.new("RGB", (64, 64)).save(p)
    url = store.url_for(store.save_bytes(p.read_bytes(), kind="panel")["asset_id"])
    monkeypatch.setattr(settings.api, "visionModel", "vis")
    monkeypatch.setattr(settings.api, "endpoint", "http://llm/v1")
    monkeypatch.setattr(settings.api, "api_key", "")
    monkeypatch.setattr(speakers, "_failed_at", None)
    speakers._cache.clear()
    state = types.SimpleNamespace(calls=[], reply=lambda body: (200, '{"Ann": 2, "Bob": 1}'), url=url)

    def handle(request):
        body = json.loads(request.content)
        state.calls.append(body)
        code, text = state.reply(body)
        return httpx.Response(code, json={"choices": [{"message": {"content": text}}]})

    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handle)))
    yield state
    speakers._cache.clear()


PROJECT = {"settings": {"characters": [{"name": "Ann", "prompt_block": "red hair"}]}}


def test_the_model_is_asked_once_and_only_when_told(model):
    panel = {"characters": ["Ann", "Bob"], "image": model.url}
    assert speakers.known_faces_by_name(PROJECT, panel, _f(LEFT, RIGHT)) is None
    assert not model.calls
    for _ in range(2):
        assert speakers.faces_by_name(PROJECT, panel, _f(LEFT, RIGHT), ask=True) == {"ann": 1, "bob": 0}
    assert len(model.calls) == 1
    assert speakers.known_faces_by_name(PROJECT, panel, _f(LEFT, RIGHT)) == {"ann": 1, "bob": 0}
    body = model.calls[0]
    assert body["model"] == "vis" and "red hair" in body["messages"][0]["content"][1]["text"]
    # nothing to tell them apart by: not asked
    assert speakers.faces_by_name({}, dict(panel, characters=["Xq", "Zq"]), _f(LEFT, RIGHT), ask=True) is None
    assert len(model.calls) == 1


def test_without_structured_output(model):
    model.reply = lambda body: (400, "") if "response_format" in body else (200, '{"Ann": 1, "Bob": 0}')
    panel = {"characters": ["Ann", "Bob"], "image": model.url}
    assert speakers.faces_by_name(PROJECT, panel, _f(LEFT, RIGHT), ask=True) == {"ann": 0}


def test_a_failure_is_not_asked_again_at_once(model):
    model.reply = lambda body: (500, "")
    panel = {"characters": ["Ann", "Bob"], "image": model.url}
    for _ in range(3):
        assert speakers.faces_by_name(PROJECT, panel, _f(LEFT, RIGHT), ask=True) is None
    assert len(model.calls) == 1 and not speakers.available()


def test_a_cut_off_or_unreadable_answer_is_asked_again(model):
    panel = {"characters": ["Ann", "Bob"], "image": model.url}
    model.reply = lambda body: (200, "hm")
    assert speakers.faces_by_name(PROJECT, panel, _f(LEFT, RIGHT), ask=True) is None
    model.reply = lambda body: (200, '{"Ann": 2, "Bob": 1}')
    assert speakers.faces_by_name(PROJECT, panel, _f(LEFT, RIGHT), ask=True) == {"ann": 1, "bob": 0}


def test_a_trickling_server_is_given_up(model, monkeypatch):
    import time
    monkeypatch.setattr(speakers, "_post", lambda *a: time.sleep(5))
    panel = {"characters": ["Ann", "Bob"], "image": model.url}
    start = time.monotonic()
    assert speakers.faces_by_name(PROJECT, panel, _f(LEFT, RIGHT), ask=True, until=start + 0.3) is None
    assert time.monotonic() - start < 2 and not speakers.available()


def test_the_key_is_never_logged(model, monkeypatch, caplog):
    monkeypatch.setattr(settings.api, "api_key", "sk-SECRET\n")
    monkeypatch.setattr(settings.api, "endpoint", "http://user:PASSWD@host/v1?key=QSECRET")
    model.reply = lambda body: (500, "")
    panel = {"characters": ["Ann", "Bob"], "image": model.url}
    monkeypatch.setattr(speakers, "_post", lambda url, headers, *a: (_ for _ in ()).throw(ValueError(f"{url} {headers}")))
    assert speakers.faces_by_name(PROJECT, panel, _f(LEFT, RIGHT), ask=True) is None
    assert "not asked" in caplog.text and "SECRET" not in caplog.text and "PASSWD" not in caplog.text


def test_page_endpoints_ask_before_the_lock(monkeypatch):
    asked = []
    monkeypatch.setattr(faces, "_model_stamp", lambda: ("m", 1, 1))
    monkeypatch.setattr(faces, "faces_of", lambda src, detect=True: _f(LEFT, RIGHT))
    monkeypatch.setattr(speakers, "available", lambda: True)
    monkeypatch.setattr(speakers, "faces_by_name", lambda pr, p, f, ask=False, until=None: asked.append(p["id"]))
    from backend.storage.manager import storage
    two = ["Ann", "Bob"]
    monkeypatch.setattr(storage, "load_project", lambda pid: {"panels": [
        {"id": "a", "image": "1", "dialogue": "Ann: hi", "characters": two},
        {"id": "b", "image": "2", "dialogue": "hi", "characters": two},
        {"id": "c", "image": "3", "dialogue": "hi", "characters": ["Ann"]}]})
    handler = faces.detect_first(lambda project_id, req: list(asked))
    ns = types.SimpleNamespace
    assert handler(project_id="p", req=ns(panel_ids=["a", "b", "c"], bubbles={})) == ["a", "c"]
    asked.clear()
    assert handler(project_id="p", req=ns(panel_ids=["a"], bubbles={"aimTails": False})) == []
    # one entry's opt-out holds whatever the others want
    for off in ({"aimTails": False}, {"mode": "none"}):
        asked.clear()
        assert handler(project_id="p", req=ns(add=[
            ns(panel_ids=["a"], bubbles=off), ns(panel_ids=["c"], bubbles={})])) == ["c"]
    asked.clear()
    assert handler(project_id="p", req=ns(bubbles={"aimTails": False}, apply=True)) == []


# --- stars ------------------------------------------------------------------

@pytest.mark.parametrize("text,yes", [
    ("I am *so* sorry!", True), ("*Oh no!*", True), ("(*really*)", True), ("2 * 3 * 4", False),
    ("a*b*c", False), ("5* hotel", False), ("plain", False), ("*a* and 2 * 3 * 4", False), ("我*真的*不知道", True),
])
def test_what_counts_as_emphasis(text, yes):
    assert has_emphasis(text) is yes


def test_starred_words_are_emphasis_on_auto_balloons():
    a, b = _build("Ann: I am *so* sorry!\nBob: 2 * 3 * 4 is 24.")
    assert a["markup"] == "stars" and a["text"] == "I am *so* sorry!" and "markup" not in b
    assert _fitted_size(a, PAGE) is not None


def test_vertical_balloons_drop_the_stars_too():
    (b,) = _build("我*真的*不知道啊", people=None, opts={"vertical": True})
    assert b["direction"] == "vertical" and b["markup"] == "stars"


def test_vision_model_setting(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.core import config
    from backend.main import app
    monkeypatch.setattr(config, "save_settings", lambda s: None)
    monkeypatch.setattr(settings.api, "visionModel", "")
    c = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    assert c.post("/api/settings/", json={"api": {"visionModel": " vis "}}).status_code == 200
    assert c.get("/api/settings/").json()["api"]["visionModel"] == "vis"


@pytest.mark.parametrize("text,out", [
    ("I am **so** sorry.", ["I am *so* sorry."]),
    ("*Stop it! Now!* Please.", ["*Stop it!*", "*Now!*", "Please."]),
    ("*One! Two! Three!*", ["*One!*", "*Two!*", "*Three!*"]),
    ("5* hotel! 4* hotel!", ["5* hotel!", "4* hotel!"]),
    ("**One! Two!**", ["*One!*", "*Two!*"]),
    ("走！*快走！*", ["走！", "*快走！*"]),
    ('"*Wait!*"', ["*Wait!*"]),
    ('Ann: "*Wait!*" Go!', ['Ann: "*Wait!*"', "Go!"]),
    ("Stop! *Now!*", ["Stop!", "*Now!*"]),
    ("你*真的！*不行！", ["你*真的！*", "不行！"]),
    ("'*Stop! Now!*' Ann says.", ["*Stop!*", "*Now!*"]),
    ("Holy s***, f***", ["Holy s***, f***"]),
    ("This sh** is f***ed", ["This sh** is f***ed"]),
    ("f**k that s**t", ["f**k that s**t"]),
    ("What the f***! S*** man", ["What the f***!", "S*** man"]),
    ("2**3**4 is big", ["2**3**4 is big"]),
    ("*Gasp!\nBob: 5* hotel!", ["*Gasp!", "Bob: 5* hotel!"]),
    ("I *hate\nBob: you* say", ["I *hate", "Bob: you* say"]),
    ("(*Wait!*) Go!", ["(*Wait!*)", "Go!"]),
    ("*Wait!*, he", ["*Wait!*,", "he"]),
    ("Plain! Text!", ["Plain!", "Text!"]),
])
def test_split_and_doubled_stars(text, out):
    assert [t.strip() for _, t in parse_dialogue(text)] == out
