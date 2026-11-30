"""Auto balloons stay inside their panel, and Latin text never gets full-width
curly quotes."""
import itertools
import time

import pytest
from PIL import ImageFont

from backend.assembly import _fitted_size, _make_bubble, build_page
from backend.render import bubbles, fonts

SHORT = "Oh, no!"
MID = "Can I buy you a replacement? Or, better yet, a cookie?"
LONG = ("Your day looks like it might have been heavy too. No offense, but you have got "
        "that look of someone who sat in a circle of folding chairs.")


def _page(dialogue, template, vertical, reading="ltr", characters=(), shot=None, n=8):
    panels = [{"id": f"p{i}", "scene": "s", "image": "data:x", "dialogue": dialogue,
               "characters": list(characters), "shot": shot} for i in range(n)]
    page, _ = build_page({"template": template, "panel_ids": [p["id"] for p in panels],
                          "reading": reading, "bubbles": {"vertical": vertical}},
                         {"panels": panels})
    slots = [e for e in page["elements"] if e["type"] == "image"]
    balloons = [e for e in page["elements"] if e["type"] == "bubble"]
    return slots, balloons


def _inside(b, s, eps=0.05):
    return (b["x"] >= s["x"] - eps and b["y"] >= s["y"] - eps
            and b["x"] + b["width"] <= s["x"] + s["width"] + eps
            and b["y"] + b["height"] <= s["y"] + s["height"] + eps)


def _overlap(a, b, eps=0.05):
    return (a["x"] < b["x"] + b["width"] - eps and b["x"] < a["x"] + a["width"] - eps
            and a["y"] < b["y"] + b["height"] - eps and b["y"] < a["y"] + a["height"] - eps)


@pytest.mark.parametrize("template", ["manga-2v", "manga-2h", "manga-3", "manga-4", "manga-6",
                                      "grid-23", "photo-grid-4"])
@pytest.mark.parametrize("vertical,dialogue", [
    (False, f"{SHORT}\n{MID}"), (False, f"{SHORT}\n{MID}\n{SHORT}"), (False, MID), (False, LONG),
    (True, "你好！\n快跑！"), (True, "明日午时若不下雨\n我便砸了你这卦摊\n哼！"),
    (False, "明日午时若不下雨。\n快跑！"),
])
def test_balloons_and_tails_stay_in_their_panel_without_overlap(template, vertical, dialogue):
    for reading in ("ltr", "rtl"):
        slots, balloons = _page(dialogue, {"kind": "builtin", "id": template}, vertical, reading)
        assert balloons
        for b in balloons:
            body_and_tail = dict(b, height=b["height"] + 0.144 * min(b["width"] * 6, b["height"] * 9) / 9)
            assert any(_inside(body_and_tail, s) for s in slots), (b["text"], b)
        for a, b in itertools.combinations(balloons, 2):
            assert not _overlap(a, b), (a["text"], b["text"])


def test_reading_order_side_by_side():
    tall = {"kind": "custom", "elements": [
        {"type": "image-slot", "x": 2, "y": 2, "width": 96, "height": 20}]}
    for reading, first_left in (("ltr", True), ("rtl", False)):
        _, (a, b) = _page("明日午时若不下雨我便砸了你这卦摊\n明日午时若不下雨我便砸了你", tall,
                          True, reading, n=1)
        assert (a["x"] < b["x"]) is first_left and a["y"] == b["y"]


def test_one_balloon_keeps_its_size_and_stacks_do_not_overlap_by_height():
    slot = {"kind": "custom", "elements": [
        {"type": "image-slot", "x": 2, "y": 2, "width": 96, "height": 96}]}
    _, (one,) = _page(MID, slot, False, n=1)[0], _page("Hello there", slot, False, n=1)[1]
    assert one["x"] == pytest.approx(2 + 96 * 0.05)
    _, els = _page(f"{LONG}\n{SHORT}\n{SHORT}", slot, False, n=1)
    for a, b in zip(els, els[1:]):
        assert b["y"] >= a["y"] + a["height"]


PAGE = {"width": 600, "height": 900}
LONG_CJK = "我告诉过你那个守灯塔的老人那天晚上再也没有回家，所有人都在等他，可是他没有来"
SENT = "I told you that the old lighthouse keeper never came home that night, "


def _fits(b, page=PAGE):
    return _fitted_size(b, page) is not None


@pytest.mark.parametrize("template", ["manga-2v", "manga-3", "manga-4", "manga-6", "grid-23"])
@pytest.mark.parametrize("shot", [None, "close-up"])
@pytest.mark.parametrize("vertical,dialogue", [
    (False, f"{SHORT}\n{MID}"), (False, LONG), (False, f"{MID}\n{SHORT}\n{MID}"),
    (True, LONG_CJK), (True, f"{LONG_CJK}\n{LONG_CJK}"), (True, MID), (True, LONG),
])
def test_placed_text_is_not_cut_off(template, shot, vertical, dialogue):
    """No balloon whose text fits at its natural size is made too small."""
    slots, balloons = _page(dialogue, {"kind": "builtin", "id": template}, vertical, shot=shot)
    opts = {"vertical": vertical}
    for b in balloons:
        # each slot's balloon is compared with the roomiest one it could have had
        assert _fits(b) or not any(
            _fits(_make_bubble(b["text"], slot, PAGE, opts, shot=shot)) for slot in slots), (b["text"], b["width"], b["height"])


@pytest.mark.parametrize("box", [(2, 2, 96, 20), (2, 2, 47, 23), (2, 2, 47, 30.67), (2, 2, 30.67, 30.67),
                                 (2, 2, 30, 8), (2, 90, 96, 8)])
@pytest.mark.parametrize("vertical", [False, True])
@pytest.mark.parametrize("shot", [None, "close-up"])
@pytest.mark.parametrize("n", [3, 6, 10])
def test_squeezing_never_costs_words(box, vertical, shot, n):
    slot = dict(zip(("x", "y", "width", "height"), box), type="image-slot")
    _, balloons = _page(SENT * n, {"kind": "custom", "elements": [slot]}, vertical, shot=shot, n=1)
    for b in balloons:
        natural = _make_bubble(b["text"], slot, PAGE, {"vertical": vertical}, shot=shot)
        assert _fits(b) or (not _fits(natural) and b["height"] >= natural["height"] - 0.01)
        assert b["y"] >= 0.99 and b["y"] + b["height"] <= 99.01


def test_dialogue_that_cannot_fit_spills():
    tiny = {"kind": "custom", "elements": [
        {"type": "image-slot", "x": 2, "y": 2, "width": 30, "height": 8}]}
    slots, balloons = _page(LONG, tiny, False, n=1)
    assert not all(_inside(b, slots[0]) for b in balloons)
    assert all(_fits(b) for b in balloons)


HORIZ = (2, 2, 96, 20)


@pytest.mark.parametrize("box,vertical,dialogue,shrinks", [
    (HORIZ, False, "\n".join([LONG] * 3), True),
    ((2, 2, 47, 20), False, LONG, False),
    ((2, 2, 47, 14), True, "\n".join(["明日午时若不下雨我便砸了你这卦摊"] * 3), False),
    ((2, 2, 96, 8), True, "明日午时若不下雨我便砸了你这卦摊", False),
])
def test_squeezed_balloon_is_drawn_at_its_stored_size(box, vertical, dialogue, shrinks):
    slot = dict(zip(("x", "y", "width", "height"), box), type="image-slot")
    _, balloons = _page(dialogue, {"kind": "custom", "elements": [slot]}, vertical, n=1)
    if shrinks:
        assert any(b["fontSize"] < 14 for b in balloons)
    for b in balloons:
        size = _fitted_size(b, PAGE)
        assert size >= 0.5 * 14             # never shrunk a second time
        assert b["fontSize"] in (14, size)


def test_stack_taller_than_the_page_stays_on_it():
    panels = [{"id": "p", "scene": "s", "image": "x", "dialogue": "\n".join([LONG] * 3)}]
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 47, "height": 47}
    page, _ = build_page({"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"],
                          "bubbles": {"vertical": False, "fontSize": 60}}, {"panels": panels})
    for b in page["elements"]:
        if b["type"] == "bubble":
            assert b["y"] >= 1 and b["y"] + b["height"] <= 99.01


def test_closeup_stays_slim_when_that_fits():
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 47, "height": 23}
    _, (b,) = _page(LONG.replace(". ", ", "), {"kind": "custom", "elements": [slot]}, False, shot="close-up", n=1)
    assert b["width"] <= 47 * 0.6 + 0.01 and _inside(b, slot) and _fits(b)


def test_huge_dialogue_stays_fast():
    start = time.monotonic()
    _page("你好" * 5000, {"kind": "builtin", "id": "manga-6"}, False, n=1)
    assert time.monotonic() - start < 3


@pytest.mark.parametrize("box", [(5, -25, 60, 24), (5, 99.2, 60, 24), (99.5, 10, 30, 30),
                                 (-20, 10, 24, 40), (-40, 10, 30, 30)])
@pytest.mark.parametrize("vertical", [False, True])
def test_slots_off_the_page_keep_their_dialogue_on_it(box, vertical):
    slot = dict(zip(("x", "y", "width", "height"), box), type="image-slot")
    _, balloons = _page(f"{MID}\n{MID}\n{MID}", {"kind": "custom", "elements": [slot]}, vertical, n=1)
    for b in balloons:
        assert 0.99 <= b["x"] and b["x"] + b["width"] <= 99.01
        assert 0.99 <= b["y"] and b["y"] + b["height"] <= 99.01
        assert _fits(b)
    for a, b in itertools.combinations(balloons, 2):
        assert not _overlap(a, b)


@pytest.mark.parametrize("w,h", [(800, 4800), (1650, 2550)])
def test_other_page_sizes(w, h):
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 96, "height": 30}
    panel = {"id": "p", "scene": "s", "image": "x", "dialogue": f"{MID}\n{LONG}"}
    page, _ = build_page({"template": {"kind": "custom", "elements": [slot], "width": w, "height": h},
                          "panel_ids": ["p"], "bubbles": {"vertical": False}}, {"panels": [panel]})
    balloons = [e for e in page["elements"] if e["type"] == "bubble"]
    assert balloons and all(_inside(b, slot) and _fits(b, page) for b in balloons)


# --- curly quotes -----------------------------------------------------------

class _Font:
    size = 100

    def __init__(self, name, quote):
        self.path, self.quote = name, quote

    def getlength(self, text):
        return sum(self.quote if c in fonts.QUOTES else 50 for c in text)

    def getmetrics(self):
        return 80, 20


@pytest.fixture
def chain(monkeypatch):
    cover = frozenset(range(0x20, 0x3000)) | {0x4F60, 0x597D}
    monkeypatch.setattr(fonts, "_cmap", lambda p: cover)
    cjk, latin = _Font("cjk", 100), _Font("latin", 25)
    return fonts.FontChain([cjk, latin]), cjk, latin


def _quote_font(chain, text, latin):
    cells = bubbles._cells(text)
    segs = bubbles.Styled(chain, latin=latin).segments(cells)
    return next(f for t, f, _ in segs if any(c in fonts.QUOTES for c in t))


def test_latin_quotes_use_a_narrow_font(chain):
    c, cjk, latin = chain
    assert _quote_font(c, "It’s", True) is latin
    assert _quote_font(c, "“Hi", True) is latin
    assert _quote_font(c, "你“好”", False) is cjk          # CJK text: unchanged
    assert _quote_font(c, "你It’s好", False) is latin      # a Latin word's apostrophe
    assert bubbles.Styled(c, latin=True).getlength(bubbles._cells("It’s")) == 175


def test_a_mixed_word_that_fits_is_not_broken(chain):
    styled = bubbles.Styled(chain[0])
    # "It’s" inside CJK is 3 * 50 + 25 wide
    assert bubbles._wrap_text(styled, "你It’s好", 180) == ["你", "It’s", "好"]


def test_a_narrow_primary_keeps_its_quotes(monkeypatch):
    monkeypatch.setattr(fonts, "_cmap", lambda p: frozenset(range(0x3000)))
    own, other = _Font("own", 26), _Font("other", 20)
    c = fonts.FontChain([own, other])
    assert _quote_font(c, "It’s", True) is own
    only = fonts.FontChain([_Font("cjk", 100)])
    assert _quote_font(only, "It’s", True) is only.primary      # nothing better


def test_is_latin():
    assert bubbles.is_latin("“1984”") and bubbles.is_latin("“Привет”")
    assert bubbles.is_latin("It’s fine") and not bubbles.is_latin("你It’s")
    assert not bubbles.is_latin("“……”")


def test_rendered_apostrophe_is_narrow_without_a_lettering_font(monkeypatch, tmp_path):
    monkeypatch.setattr(fonts, "_USER_FONT_DIR", tmp_path / "none")
    for cache in (fonts._cache, fonts._chain_cache, fonts._find_cache):
        cache.clear()
    try:
        styled = bubbles._styled(40, False, "It’s")
        width = styled.getlength(bubbles._cells("It’s")) - styled.getlength(bubbles._cells("Its"))
        narrow_exists = any(f.getlength("’") < 0.7 * 40 for f in styled.chain.fonts
                            if isinstance(f, ImageFont.FreeTypeFont))
        if narrow_exists:
            assert width < 0.7 * 40
    finally:
        for cache in (fonts._cache, fonts._chain_cache, fonts._find_cache):
            cache.clear()
