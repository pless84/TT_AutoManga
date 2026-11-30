"""Auto balloons stay inside their panel, and Latin text never gets full-width
curly quotes."""
import itertools

import pytest
from PIL import ImageFont

from backend.assembly import build_page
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


def _text_fits(b):
    """The renderer's own fit check passes at the font size it settles on."""
    ew, eh = int(b["width"] * 6), int(b["height"] * 9)
    chain = bubbles._fit_font_size(b, ew, eh, 10, False, 1)
    vertical = b["direction"] == "vertical"
    styled = bubbles._styled(chain.size, False, "" if vertical else b["text"])
    _, ext = bubbles._text_layout(b["text"], ew, eh, 10, styled, float(chain.size), vertical)
    return bubbles._extents_fit_shape(ext, "speech", ew, eh, 2)


@pytest.mark.parametrize("template", ["manga-2v", "manga-3", "manga-4", "manga-6", "grid-23"])
@pytest.mark.parametrize("vertical,dialogue", [(False, f"{SHORT}\n{MID}"), (False, LONG),
                                               (False, f"{MID}\n{SHORT}\n{MID}")])
def test_placed_text_is_not_cut_off(template, vertical, dialogue):
    _, balloons = _page(dialogue, {"kind": "builtin", "id": template}, vertical)
    for b in balloons:
        assert _text_fits(b), (b["text"], b["width"], b["height"])


def test_dialogue_that_cannot_fit_spills_rather_than_losing_words():
    tiny = {"kind": "custom", "elements": [
        {"type": "image-slot", "x": 2, "y": 2, "width": 30, "height": 8}]}
    slots, balloons = _page(LONG, tiny, False, n=1)
    assert not all(_inside(b, slots[0]) for b in balloons)
    assert all(b["y"] + b["height"] <= 99.1 for b in balloons)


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


def test_a_narrow_primary_keeps_its_quotes(monkeypatch):
    monkeypatch.setattr(fonts, "_cmap", lambda p: frozenset(range(0x3000)))
    own, other = _Font("own", 26), _Font("other", 20)
    c = fonts.FontChain([own, other])
    assert _quote_font(c, "It’s", True) is own
    only = fonts.FontChain([_Font("cjk", 100)])
    assert _quote_font(only, "It’s", True) is only.primary      # nothing better


def test_is_latin():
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
