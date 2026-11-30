"""Auto balloons keep faces clear (no face model needed: faces are given)."""
import itertools
import types

import pytest
from PIL import Image

from backend import face_avoid, faces
from backend.assembly import _face_boxes, _fitted_size, build_page

PAGE = {"width": 600, "height": 900}
MID = "Can I buy you a replacement? Or, better yet, a cookie?"
CJK = "明日午时若不下雨\n我便砸了你这卦摊"
TOP_LEFT = (0.02, 0.02, 0.6, 0.35)
MIDDLE = (0.3, 0.35, 0.7, 0.65)


def _build(dialogue, boxes, box=(2, 2, 47, 47), vertical=False, reading="ltr", opts=None, size=None, shot=None):
    slot = dict(zip(("x", "y", "width", "height"), box), type="image-slot")
    if size is None:
        size = (round(box[2] * 6), round(box[3] * 9))      # same aspect: no crop
    found = faces.Faces(size[0], size[1], boxes) if boxes is not None else None
    page, _ = build_page(
        {"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"], "reading": reading,
         "bubbles": {"vertical": vertical, **(opts or {})}},
        {"panels": [{"id": "p", "scene": "s", "image": "x", "dialogue": dialogue, "shot": shot}]},
        lambda src: found)
    s = next(e for e in page["elements"] if e["type"] == "image")
    marked = face_avoid.make_faces(_face_boxes(s, PAGE, found)) if boxes else []
    return s, marked, [e for e in page["elements"] if e["type"] == "bubble"]


def _hidden(balloons, marked):
    return sum(face_avoid.covered(b, marked, PAGE) for b in balloons)


@pytest.mark.parametrize("vertical,dialogue", [(False, "Oh, no!"), (False, MID), (True, "你好！"), (True, CJK)])
@pytest.mark.parametrize("boxes", [[TOP_LEFT], [MIDDLE], [TOP_LEFT, (0.62, 0.1, 0.95, 0.4)]])
@pytest.mark.parametrize("reading", ["ltr", "rtl"])
def test_balloons_leave_faces_clear(vertical, dialogue, boxes, reading):
    slot, marked, balloons = _build(dialogue, boxes, vertical=vertical, reading=reading)
    assert balloons and _hidden(balloons, marked) == 0
    for b in balloons:
        assert b["x"] >= slot["x"] and b["x"] + b["width"] <= slot["x"] + slot["width"]
        assert b["y"] >= slot["y"] and b["y"] + b["height"] <= slot["y"] + slot["height"]
        assert _fitted_size(b, PAGE) is not None
    for a, b in itertools.combinations(balloons, 2):
        assert face_avoid._apart(a, b)
    for a, b in zip(balloons, balloons[1:]):
        assert face_avoid._follows(a, b, reading == "ltr")


def test_nothing_changes_without_faces_or_when_they_are_clear():
    plain = _build(MID, None)[2]
    keys = ("x", "y", "width", "height", "fontSize", "tailPosition")
    for boxes in ([], [(0.4, 0.9, 0.6, 1.0)]):
        assert [[b[k] for k in keys] for b in _build(MID, boxes)[2]] == [[b[k] for k in keys] for b in plain]
    off = _build(MID, [TOP_LEFT], opts={"avoidFaces": False})[2]
    assert [[b[k] for k in keys] for b in off] == [[b[k] for k in keys] for b in plain]


def test_tail_points_at_the_face_side():
    _, _, (below,) = _build("Oh, no!", [(0.0, 0.0, 1.0, 0.5)])
    assert below["tailPosition"] == "bottom"            # drawn above the balloon
    _, _, (above,) = _build("Oh, no!", [(0.0, 0.3, 1.0, 1.0)])
    assert above["tailPosition"] == "top"


def test_a_face_filling_the_panel_never_costs_words_or_the_panel():
    slot, marked, balloons = _build(MID, [(0.0, 0.0, 1.0, 1.0)])
    assert "".join(b["text"] for b in balloons).replace(" ", "") == MID.replace(" ", "")
    assert all(_fitted_size(b, PAGE) is not None for b in balloons)


def test_faces_never_make_coverage_worse():
    boxes = [(0.05, 0.05, 0.5, 0.55), (0.45, 0.3, 0.95, 0.9)]
    for dialogue in (MID, f"{MID}\n{MID}\n{MID}"):
        _, marked, smart = _build(dialogue, boxes)
        _, _, plain = _build(dialogue, None)
        assert _hidden(smart, marked) <= _hidden(plain, marked)


def test_main_faces_matter_more_than_background_ones():
    big, small = face_avoid.make_faces([(0, 0, 40, 40), (50, 50, 60, 60)])
    assert big.weight == 1 and small.weight == pytest.approx(0.25)


def test_face_boxes_follow_the_crop():
    slot = {"x": 10, "y": 20, "width": 40, "height": 40}        # 240 x 360 px
    # a wide picture: only its middle third is shown
    f = faces.Faces(720, 360, [(0.4, 0.5, 0.6, 1.0), (0.0, 0.0, 0.2, 0.2)])
    (box,) = _face_boxes(slot, PAGE, f)
    assert box == pytest.approx((10 + 40 * 0.2, 40, 10 + 40 * 0.8, 60))
    slot["cropArea"] = {"x": 0, "y": 0, "width": 0.5, "height": 1}
    assert len(_face_boxes(slot, PAGE, f)) == 2


def test_wrong_face_data_is_ignored():
    assert _face_boxes({"x": 0, "y": 0, "width": 0, "height": 10}, PAGE, faces.Faces(1, 1, [MIDDLE])) == []
    assert _face_boxes({"x": 0, "y": 0, "width": 9, "height": 10}, PAGE, faces.Faces(0, 1, [MIDDLE])) == []


# --- detection --------------------------------------------------------------

def test_letterbox_and_nms(monkeypatch):
    # a 200x100 picture is scaled by 3.2 to 640x320 at y offset 160
    raw = [[320, 320, 64, 64, 0.9], [322, 321, 64, 64, 0.8], [64, 192, 32, 32, 0.6], [-50, 200, 40, 40, 0.5]]
    monkeypatch.setattr(faces, "_run", lambda s, img: raw if img.size == (640, 640) else [])
    f = faces._detect(object(), Image.new("RGB", (200, 100)))
    assert (f.width, f.height) == (200, 100)
    assert f.boxes[0] == pytest.approx((0.45, 0.4, 0.55, 0.6))
    assert f.boxes[1] == pytest.approx((48 / 640, 16 / 320, 80 / 640, 48 / 320))
    assert len(f.boxes) == 2        # the near-duplicate and the off-picture box are dropped


def test_no_model_means_no_faces(monkeypatch, tmp_path):
    monkeypatch.setattr(faces, "MODEL_PATH", tmp_path / "none.onnx")
    assert faces.faces_of("/api/assets/file/x") is None


def test_a_broken_model_is_tried_once_and_never_raises(monkeypatch, tmp_path):
    bad = tmp_path / "model.onnx"
    bad.write_bytes(b"not a model")
    monkeypatch.setattr(faces, "MODEL_PATH", bad)
    monkeypatch.setattr(faces, "_session_stamp", None)
    stamp = faces._model_stamp()
    assert faces._load(stamp) is None and faces._session_stamp == stamp
    assert faces._load(stamp) is None


def test_faces_are_cached_per_file(monkeypatch, tmp_path):
    from backend.storage import asset_store as astore_mod
    store = astore_mod.AssetStore(tmp_path / "assets", tmp_path / "assets" / "index.json")
    monkeypatch.setattr(astore_mod, "asset_store", store)
    model = tmp_path / "model.onnx"
    model.write_bytes(b"m")
    monkeypatch.setattr(faces, "MODEL_PATH", model)
    monkeypatch.setattr(faces, "_load", lambda stamp: object())
    calls = []
    monkeypatch.setattr(faces, "_run", lambda s, img: calls.append(1) or [[320, 320, 100, 100, 0.9]])
    faces._cache.clear()
    import io
    buf = io.BytesIO()
    Image.new("RGB", (64, 64)).save(buf, format="PNG")
    url = store.url_for(store.save_bytes(buf.getvalue(), kind="panel")["asset_id"])
    assert faces.faces_of(url).boxes and faces.faces_of(url).boxes and len(calls) == 1
    assert faces.faces_of("data:image/png;base64,xx") is None
    assert faces.faces_of("/etc/passwd") is None
    faces._cache.clear()


def test_endpoints_look_before_taking_the_lock(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(faces, "_model_stamp", lambda: ("m", 1, 1))
    monkeypatch.setattr(faces, "faces_of", lambda src: seen.append(src))
    from backend.storage.manager import storage
    monkeypatch.setattr(storage, "load_project", lambda pid: {"panels": [
        {"id": "a", "image": "1", "dialogue": "hi"}, {"id": "b", "image": "2"},
        {"id": "c", "image": "3", "dialogue": "yo"}]})
    handler = faces.detect_first(lambda project_id, req: list(seen))
    ns = types.SimpleNamespace
    assert handler(project_id="p", req=ns(panel_ids=["a", "b"], bubbles={})) == ["1"]
    seen.clear()
    assert handler(project_id="p", req=ns(panel_ids=["a"], bubbles={"mode": "none"})) == []
    assert handler(project_id="p", req=ns(panel_ids=["a"], bubbles={"avoidFaces": False, "aimTails": False})) == []
    assert handler(project_id="p", req=ns(add=[ns(panel_ids=["c"], bubbles={})])) == ["3"]
    seen.clear()
    assert handler(project_id="p", req=ns(bubbles={}, apply=True)) == ["1", "3"]
    seen.clear()
    assert handler(project_id="p", req=ns(bubbles={}, apply=False)) == []


def test_a_narrow_shape_is_found_beside_another_balloon():
    """Two faces side by side in a low panel: both balloons fit under them."""
    _, marked, balloons = _build(MID, [(0.14, 0.0, 0.48, 0.47), (0.53, 0.17, 0.89, 0.64)],
                                 box=(2, 34.67, 47, 30.67))
    assert len(balloons) == 2 and _hidden(balloons, marked) == 0


@pytest.mark.parametrize("extra,opts", [
    ({}, {"fontSize": 0}), ({"imageScale": "1.2"}, {}), ({"imageOffsetX": "a"}, {}),
    ({"cropArea": [1]}, {}), ({"cropArea": {"x": None}}, {}), ({"cropArea": {"x": "0"}}, {}),
])
def test_odd_input_keeps_the_plain_placement(extra, opts):
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 47, "height": 47, **extra}
    spec = {"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"],
            "bubbles": {"vertical": False, **opts}}
    project = {"panels": [{"id": "p", "scene": "s", "image": "x", "dialogue": MID}]}
    keys = ("x", "y", "width", "height")
    plain, smart = (build_page(spec, project, f)[0] for f in
                    (None, lambda src: faces.Faces(282, 423, [TOP_LEFT])))
    assert [[e[k] for k in keys] for e in smart["elements"]] == [[e[k] for k in keys] for e in plain["elements"]]


def test_template_pictures_and_rotated_slots_are_left_alone():
    asked = []
    for extra, image in (({"src": "t"}, None), ({"rotation": 5}, "x")):
        slot = {"type": "image-slot", "x": 2, "y": 2, "width": 47, "height": 47, **extra}
        build_page({"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"]},
                   {"panels": [{"id": "p", "scene": "s", "image": image, "dialogue": "Hi"}]}, asked.append)
    assert asked == []


def test_reading_order_holds_between_all_balloons():
    """Every later balloon follows every earlier one, not only its neighbour."""
    for reading in ("ltr", "rtl"):
        for boxes in ([MIDDLE], [TOP_LEFT, (0.5, 0.4, 0.9, 0.8)], [(0.3, 0.0, 0.7, 0.5)]):
            _, marked, els = _build("Hi!\nNo!\nWhy?", boxes, box=(2, 2, 96, 30), reading=reading)
            _, _, plain = _build("Hi!\nNo!\nWhy?", None, box=(2, 2, 96, 30), reading=reading)
            if [e["x"] for e in els] != [e["x"] for e in plain]:
                for a, b in itertools.combinations(els, 2):
                    assert face_avoid._follows(a, b, reading == "ltr")


def test_follows():
    def el(x, y, w=10, h=10):
        return {"x": x, "y": y, "width": w, "height": h}
    assert face_avoid._follows(el(0, 0), el(0, 20), True)
    assert face_avoid._follows(el(0, 0), el(20, 0), True)
    assert not face_avoid._follows(el(0, 0), el(20, 0), False)
    assert not face_avoid._follows(el(0, 20), el(20, 0), True)      # clearly above
    assert not face_avoid._follows(el(0, 20, 10, 30), el(20, 6, 10, 5), True)   # above a tall one
    assert not face_avoid._follows(el(20, 0), el(0, 5), True)       # beside it, on the wrong side
    assert not face_avoid._follows(el(20, 0, 10, 30), el(0, 20, 10, 5), True)
    assert face_avoid._follows(el(0, 0, 10, 30), el(20, 2, 10, 5), True)
    assert not face_avoid._follows(el(0, 0), el(5, 5), True)        # overlapping


def test_hidden_counts_each_spot_once():
    (f,) = face_avoid.make_faces([(0, 0, 10, 10)])
    el = {"x": -20, "y": -20, "width": 50, "height": 50}
    assert face_avoid.hidden([el], [f], PAGE) == 1 == face_avoid.hidden([el, el], [f], PAGE)
    assert face_avoid.hidden([], [f], PAGE) == 0


@pytest.mark.parametrize("size", [48, 11.5, 14])
def test_stored_size_is_the_drawn_size(size):
    for shot in (None, "close-up"):
        _, _, els = _build("我便砸了你这卦摊", [TOP_LEFT], opts={"fontSize": size}, shot=shot)
        _, _, plain = _build("我便砸了你这卦摊", None, opts={"fontSize": size}, shot=shot)
        if [e["x"] for e in els] != [e["x"] for e in plain] and els[0]["fontSize"] != size:
            assert _fitted_size(els[0], PAGE) == els[0]["fontSize"] <= size


def test_failed_detection_is_remembered_and_the_lock_never_detects(monkeypatch, tmp_path):
    from backend.render import resolve
    model = tmp_path / "model.onnx"
    model.write_bytes(b"m")
    monkeypatch.setattr(faces, "MODEL_PATH", model)
    monkeypatch.setattr(resolve, "ref_stamp", lambda src, store: ("f", 1, 1))
    monkeypatch.setattr(resolve, "cached_resolver", lambda store: lambda src: Image.new("RGB", (8, 8)))
    calls = []
    monkeypatch.setattr(faces, "_load", lambda stamp: object())
    monkeypatch.setattr(faces, "_detect", lambda s, i: calls.append(1) or 1 / 0)
    faces._cache.clear()
    assert faces.known_faces("a") is None and calls == []
    assert faces.faces_of("a") is None and faces.faces_of("a") is None and len(calls) == 1
    faces._cache.clear()
