"""Auto balloons are placed near their speakers (faces and people are given)."""
import itertools
import random

import pytest

from backend import face_avoid, faces
from backend.assembly import _face_boxes, _fitted_size, build_page

PAGE = {"width": 600, "height": 900}
LEFT, RIGHT = (0.1, 0.4, 0.3, 0.6), (0.7, 0.4, 0.9, 0.6)
WHO = {"ann": 0, "bob": 1}


def _build(dialogue, boxes=(LEFT, RIGHT), people=WHO, box=(2, 2, 96, 47), opts=None, reading="ltr", vertical=False):
    found = faces.Faces(round(box[2] * 6), round(box[3] * 9), list(boxes))
    page, _ = build_page(
        {"template": {"kind": "custom", "elements": [dict(zip(("x", "y", "width", "height"), box), type="image-slot")]},
         "panel_ids": ["p"], "reading": reading, "bubbles": {"vertical": vertical, **(opts or {})}},
        {"panels": [{"id": "p", "scene": "s", "image": "x", "dialogue": dialogue, "characters": ["Ann", "Bob"]}]},
        lambda src: found, lambda *a: people)
    slot = next(e for e in page["elements"] if e["type"] == "image")
    return slot, _face_boxes(slot, PAGE, found), [e for e in page["elements"] if e["type"] == "bubble"]


@pytest.mark.parametrize("reading", ["ltr", "rtl"])
@pytest.mark.parametrize("who,own", [("Ann", 0), ("Bob", 1)])
def test_a_balloon_goes_to_its_speaker(who, own, reading):
    _, boxes, (b,) = _build(f"{who}: I never said that, you know.", reading=reading)
    assert face_avoid.gap(b, boxes[own], PAGE) < face_avoid.gap(b, boxes[1 - own], PAGE)
    assert face_avoid.gap(b, boxes[own], PAGE) < 60
    assert b["y"] + b["height"] / 2 < boxes[own][3]         # not below the face


@pytest.mark.parametrize("dialogue", ["Ann: Hi!\nBob: Hello!", "Bob: Hi!\nAnn: Hello!"])
def test_each_goes_to_their_own_and_reading_order_holds(dialogue):
    _, boxes, (a, b) = _build(dialogue)
    for el in (a, b):
        own = WHO[el["speaker"].casefold()]
        assert face_avoid.gap(el, boxes[own], PAGE) < face_avoid.gap(el, boxes[1 - own], PAGE)
        assert "tailTip" in el
    assert face_avoid._follows(a, b, True)


def test_off_without_people_or_face_avoidance():
    keys = ("x", "y", "width", "height", "fontSize")
    plain = [[b[k] for k in keys] for b in _build("Bob: Hi!", people=None)[2]]
    for opts in ({"avoidFaces": False}, {"aimTails": False}):
        assert [[b[k] for k in keys] for b in _build("Bob: Hi!", opts=opts)[2]] == plain
    assert [[b[k] for k in keys] for b in _build("Bob: Hi!", people={"ann": 0})[2]] == plain


def test_never_hides_more_or_breaks_the_rules():
    random.seed(7)
    lines = ["Ann: Hi!", "Bob: I never said that, you know.", "Ann: Where? When?\nBob: Out.",
             "Bob: One! Two.\nAnn: Three, four, five, six!"]
    for _ in range(25):
        def face():
            x, y, w = random.uniform(0, .7), random.uniform(0, .7), random.uniform(.1, .3)
            return (x, y, min(1, x + w), min(1, y + w))
        boxes, box = [face(), face()], (2, 2, random.choice([47, 96]), random.choice([30, 47]))
        line, vertical = random.choice(lines), random.random() < 0.3
        slot, fb, near = _build(line, boxes, box=box, vertical=vertical)
        _, _, plain = _build(line, boxes, people=None, box=box, vertical=vertical)
        marked = face_avoid.make_faces(fb)
        bodies = [dict(b, tailPosition=None) for b in near], [dict(b, tailPosition=None) for b in plain]
        assert face_avoid.hidden(bodies[0], marked, PAGE) <= face_avoid.hidden(bodies[1], marked, PAGE) + 0.05
        assert [b["text"] for b in near] == [b["text"] for b in plain]
        for b in near:
            assert _fitted_size(b, PAGE) is not None
            assert slot["x"] <= b["x"] and b["x"] + b["width"] <= slot["x"] + slot["width"] + 0.05
            assert slot["y"] <= b["y"] and b["y"] + b["height"] <= slot["y"] + slot["height"] + 0.05
        for a, b in itertools.combinations(near, 2):
            assert face_avoid._apart(a, b)
        for a, b in zip(near, near[1:]):
            assert face_avoid._follows(a, b, True)
