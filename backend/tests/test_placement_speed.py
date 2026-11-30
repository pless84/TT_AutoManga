"""Balloon placement: worked out before the project lock and remembered."""
import random
import types

import pytest

from backend import assembly, face_avoid, faces
from backend.api.agent import pages as pages_api

PAGE = {"width": 600, "height": 900}
LEFT, RIGHT = (0.1, 0.4, 0.3, 0.6), (0.7, 0.4, 0.9, 0.6)
PEOPLE = {"ann": 0, "bob": 1}
FOUND = faces.Faces(576, 423, [LEFT, RIGHT])


def _build(dialogue="Ann: Hi!\nBob: Hello!", found=FOUND, people=PEOPLE, opts=None, size=47, shot=None):
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 96, "height": size}
    page, _ = assembly.build_page(
        {"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"], "reading": "ltr",
         "bubbles": {"vertical": False, **(opts or {})}},
        {"panels": [{"id": "p", "scene": "s", "image": "x", "dialogue": dialogue, "shot": shot,
                     "characters": ["Ann", "Bob"]}]}, lambda src: found, lambda *a: people)
    return [e for e in page["elements"] if e["type"] == "bubble"]


def _geometry(els):
    return [{k: v for k, v in e.items() if k != "id"} for e in els]


@pytest.fixture(autouse=True)
def count(monkeypatch):
    assembly._placed.clear()
    calls = []
    real = assembly._avoid_faces
    monkeypatch.setattr(assembly, "_avoid_faces", lambda *a: calls.append(1) or real(*a))
    yield calls
    assembly._placed.clear()


def test_a_remembered_placement_is_the_same_and_its_own(count):
    a = _build()
    b = _build()
    assert len(count) == 1 and _geometry(a) == _geometry(b)
    assert not {e["id"] for e in a} & {e["id"] for e in b}
    a[0]["x"] = -1
    a[0]["tailTip"]["x"] = -1
    assert _geometry(_build()) == _geometry(b)      # not shared


@pytest.mark.parametrize("change", [
    {"dialogue": "Ann: Hi!\nBob: Hello there!"}, {"found": faces.Faces(576, 423, [RIGHT, LEFT])},
    {"people": {"ann": 1, "bob": 0}}, {"opts": {"fontSize": 12}}, {"size": 40}, {"shot": "close-up"},
])
def test_whatever_decides_the_place_is_part_of_the_key(count, change):
    _build()
    _build(**change)
    assert len(count) == 2


def test_a_new_lettering_font_is_a_new_placement(count, monkeypatch):
    _build()
    monkeypatch.setattr(assembly, "fonts_stamp", lambda: [["new.ttf", 1, 1]])
    _build()
    assert len(count) == 2


def test_memory_is_bounded(monkeypatch):
    monkeypatch.setattr(assembly, "MAX_PLACED", 3)
    for n in range(6):
        _build(f"Ann: Hi {n}!")
    assert len(assembly._placed) == 3


def test_huge_text_is_not_kept():
    _build("你好" * 1500)
    assert not assembly._placed


def test_preparing_stops_in_time(count, monkeypatch):
    project = _endpoint(monkeypatch)
    spec = pages_api.BuildPageRequest(template={"kind": "builtin", "id": "manga-4"},
                                      panel_ids=["p0", "p1"]).model_dump()
    assembly.build_page(spec, project, faces.known_faces, lambda *a: PEOPLE, until=0.0)
    assert not count


def test_a_refused_request_is_not_prepared(count, monkeypatch):
    _endpoint(monkeypatch)
    monkeypatch.setattr(faces, "MAX_SPECS", 1)
    req = pages_api.BuildPageRequest(template={"kind": "builtin", "id": "manga-4"}, panel_ids=["p0"])
    handler = faces.detect_first(lambda project_id, req: len(count))
    assert handler(project_id="x", req=pages_api.ReplacePagesRequest(add=[req, req])) == 0


def _endpoint(monkeypatch):
    monkeypatch.setattr(faces, "_model_stamp", lambda: ("m", 1, 1))
    monkeypatch.setattr(faces, "faces_of", lambda src, detect=True: FOUND)
    from backend import speakers
    monkeypatch.setattr(speakers, "available", lambda: False)
    monkeypatch.setattr(speakers, "known_faces_by_name", lambda *a: PEOPLE)
    from backend.storage.manager import storage
    project = {"panels": [{"id": f"p{i}", "scene": "s", "image": f"i{i}", "dialogue": f"Ann: Hi {i}!",
                           "characters": ["Ann", "Bob"]} for i in range(5)]}
    monkeypatch.setattr(storage, "load_project", lambda pid: project)
    return project


def test_pages_are_prepared_before_the_handler(count, monkeypatch):
    project = _endpoint(monkeypatch)
    req = pages_api.BuildPageRequest(template={"kind": "builtin", "id": "manga-4"}, panel_ids=["p0", "p1"])
    handler = faces.detect_first(lambda project_id, req: len(count))
    assert handler(project_id="x", req=req) == 2
    before = len(count)
    assembly.build_page(req.model_dump(exclude={"dry_run"}), project, faces.known_faces, lambda *a: PEOPLE)
    assert len(count) == before                     # nothing left to place under the lock
    many = pages_api.ReplacePagesRequest(add=[req, pages_api.BuildPageRequest(
        template={"kind": "builtin", "id": "manga-4"}, panel_ids=["p2"])])
    assert handler(project_id="x", req=many) == before + 1


def test_planned_pages_are_prepared_too(count, monkeypatch):
    project = _endpoint(monkeypatch)
    handler = faces.detect_first(specs=pages_api._plan_specs)(lambda project_id, req: len(count))
    req = pages_api.PlanPagesRequest(panels_per_page=2, apply=True)
    assert handler(project_id="x", req=req) == 5
    for spec in pages_api._plan_specs(project, req):
        assembly.build_page(spec, project, faces.known_faces, lambda *a: PEOPLE)
    assert len(count) == 5
    assert handler(project_id="x", req=pages_api.PlanPagesRequest(apply=False)) == 5


def test_a_bad_request_still_reaches_the_handler(monkeypatch):
    _endpoint(monkeypatch)
    handler = faces.detect_first(lambda project_id, req: "handled")
    req = pages_api.BuildPageRequest(template={"kind": "builtin", "id": "no-such"}, panel_ids=["p0"])
    assert handler(project_id="x", req=req) == "handled"


# --- the lazy search gives what the full one would ----------------------------

def test_places_come_cheapest_first_and_complete():
    random.seed(3)
    for _ in range(12):
        boxes = [(random.uniform(0, 40), random.uniform(0, 40), random.uniform(50, 60), random.uniform(50, 60))
                 for _ in range(random.randint(1, 3))]
        marked = face_avoid.make_faces(boxes)
        el = {"x": 5, "y": 5, "width": 20, "height": 8, "tailPosition": random.choice(["top", "left"])}
        speaker = random.choice([None, face_avoid._Speaker(0, marked, PAGE)])
        shapes = [(0.0, {"width": 20, "height": 8}), (2.0, {"width": 14, "height": 12})]
        got = list(face_avoid._Places(el, shapes, marked, (2, 2, 98, 98), PAGE, speaker))
        assert len(got) == 2 * face_avoid.GRID_X * face_avoid.GRID_Y
        assert [c for c, _ in got] == sorted(c for c, _ in got)
        for cost, place in got[::40]:
            full = 100 * face_avoid.covered(place, marked, PAGE) \
                + (2.0 if place["width"] == 14 else 0.0) \
                + (0.01 if speaker else 0.03) * ((place["x"] - 5) ** 2 + (place["y"] - 5) ** 2) ** 0.5 \
                + (speaker.cost(place) if speaker else 0.0)
            assert cost == pytest.approx(full)
