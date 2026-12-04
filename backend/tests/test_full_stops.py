"""Long dialogue is split at full stops while there is room for balloons."""
import time

import pytest

from backend.assembly import panel_dialogue, parse_dialogue

CAST = ["Hellen", "Jack"]
DAY = "Your day looks like it might have been heavy too."
LOOK = "No offense, but you’ve got that ‘I just sat in a circle of folding chairs and shared my feelings’ look."
A, B = "I have been waiting here for you all day long.", "You never even called to say you were late."


def _texts(line, n=3, cast=CAST):
    return [t.strip() for _, t in parse_dialogue(line, cast, n)]


@pytest.mark.parametrize("line,out", [
    (f"'{DAY} {LOOK}' Hellen says.", [DAY, LOOK]),
    (f"Jack: {A} {B}", [A, B]),
    (f"{A} {B}", [A, B]),
    (f"{A} {B} {A}", [A, B, A]),
    (f"{A} {B} {A} {B}", [A, B, f"{A} {B}"]),
    ("Short one. Another one.", ["Short one. Another one."]),
    ("Jack: Good. Because I think that is exactly what I have been waiting for all day", None),
    # not a sentence's end
    ("I told you that Mr. Smith and Dr. Jones would be here waiting for us all", None),
    ("I was born in the U.S. Army hospital that my grandfather J. R. Smith once built", None),
    ("I thought we could... Well, I thought that we could just talk about it somehow", None),
    ("It costs 3.50 and version 2.0 is not any better than what we all had before it", None),
    ("It ends with a full stop and then nothing at all comes after it, that is all.", None),
    ("I talked to Det. Morgan about the case that we all heard about last week", None),
    ("The report came from Maj. Harrison and Cmdr. Riker after they left us all", None),
    ("We were reading Vol. 2 of the series when somebody knocked on our old door", None),
    ("We are meeting on Jan. 5 in the old harbor if the weather is good enough then", None),
    ("She has a Ph.D. Nobody here has ever asked her about that in all these years", None),
    ("I TALKED TO DET. MORGAN ABOUT THE CASE THAT WE ALL HEARD ABOUT LAST WEEK", None),
    ("We lay there for hours and hours in the sun. Nobody said a single word.",
     ["We lay there for hours and hours in the sun.", "Nobody said a single word."]),
    # quotes and brackets stay together
    ("She told me 'I can never go back there. Never again in my life' and left me", None),
    ("She told me (I can never go back there. Never again in my life) and left me", None),
    # captions, unknown speakers
    (f"CAPTION: {A} {B}", None), (f"Bob: {A} {B}", None), (f"[{A} {B}]", None),
    ("我等了你一整天. 你从来没有打电话来说你会迟到. " * 3, None),
])
def test_split(line, out):
    got = _texts(line)
    assert got == (out or [line.strip().removeprefix("Jack: ")])


def test_a_caption_is_kept_whole_after_its_first_sentence():
    late = "It was a very long night for all of them. The rain never stopped until the morning."
    assert _texts(f"Bob: Later! {late}") == ["Bob: Later!", late]
    # a caption is one narration box (test_caption_boxes.py)
    assert _texts(f"CAPTION: Later! {late}") == [f"CAPTION: Later! {late}"]


def test_several_emphases_are_not_cut():
    line = f"{A} *I mean it. Really so.* {B} *Bold one. And two.* {A}"
    for t in _texts(line):
        assert t.count("*") % 2 == 0


@pytest.mark.parametrize("first", [f"{A} {B}", "Wait! You are late."])
def test_the_second_piece_gets_the_speakers_side(first):
    from backend.assembly import build_page
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 96, "height": 47}
    page, _ = build_page({"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"],
                          "bubbles": {"vertical": False}},
                         {"panels": [{"id": "p", "scene": "s", "image": "x", "characters": CAST,
                                      "dialogue": f"Jack: {first}\nHellen: I am sorry."}]})
    bs = [e for e in page["elements"] if e["type"] == "bubble"]
    assert [(b["speaker"], b["tailPosition"]) for b in bs] == [("Jack", "left"), ("Jack", "left"), ("Hellen", "right")]


def test_never_more_balloons_than_room():
    assert len(_texts(f"{A} {B} {A} {B}", 1)) == 1
    assert len(_texts(f"Hi! Yo! {A} {B}")) == 3
    assert _texts(f"Hi! {A} {B}") == ["Hi!", A, B]


def test_both_halves_are_the_speakers():
    assert [w for *_, w in panel_dialogue(f"Jack: {A} {B}", CAST)] == ["Jack", "Jack"]
    assert [w for w, *_ in panel_dialogue(f"'{A} {B}' Jack says.", CAST)] == ["Jack", "Jack"]


def test_emphasis_is_carried_over():
    assert _texts(f"*{A} {B}*") == [f"*{A}*", f"*{B}*"]


def test_long_input_stays_fast():
    start = time.monotonic()
    for s in ("A. " * 20000, "'A. " * 5000, "Word word. " * 180, "(" * 30000 + ". A"):
        parse_dialogue(s, CAST)
    assert time.monotonic() - start < 3
