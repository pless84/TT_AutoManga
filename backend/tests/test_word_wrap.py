"""Word wrapping of bubble text (fixture shared with pageRenderer.test.ts)."""
import json
from pathlib import Path

import pytest

from backend.render import bubbles

CASES = json.loads((Path(__file__).parent / "fixtures" / "wrap_cases.json").read_text("utf-8"))["cases"]


class Mono:
    """Every character is 10 wide."""

    def getlength(self, text):
        return 10.0 * len(text)


def _old_wrap(text, width):
    """The character wrapping before word wrap."""
    out, line = [], ""
    for ch in text:
        if ch == "\n":
            out.append(line)
            line = ""
        elif line and 10 * (len(line) + 1) > width:
            out.append(line)
            line = ch
        else:
            line += ch
    return out + [line]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_wrap_fixture(case):
    assert bubbles._wrap_text(Mono(), case["text"], case["width"]) == case["lines"]


@pytest.mark.parametrize("text", [
    "时辰点数，由我说了算……", "「还我命来——！」\n（内心独白）……", "待って！　ここは、どこ？", "안녕 하세요 여러분!",
    "2026年11月30日、100%だ!!", "…………", "——？",
])
def test_cjk_wraps_exactly_as_before(text):
    for width in range(0, 140, 10):
        assert bubbles._wrap_text(Mono(), text, width) == _old_wrap(text, width)


def test_emphasis_cells_stay_with_their_characters():
    text, em = bubbles.parse_stars("I am *so* sorry, *really* I am")
    lines = bubbles._wrap_text(Mono(), text, 80, em)
    assert ["".join(c for c, _ in ln) for ln in lines] == ["I am so", "sorry,", "really I", "am"]
    assert ["".join(c for c, e in ln if e) for ln in lines] == ["so", "", "really", ""]


def test_emphasis_inside_a_word_does_not_split_it():
    text, em = bubbles.parse_stars("ab c*d*e")
    lines = bubbles._wrap_text(Mono(), text, 40, em)
    assert lines == [[("a", False), ("b", False)], [("c", False), ("d", True), ("e", False)]]


def test_layout_uses_whole_words():
    styled = bubbles._styled(14, False)
    text = "Can I buy you a replacement? Or, better yet, a cookie?"
    positions, _ = bubbles._text_layout(text, 120, 200, 10, styled, 14, False)
    lines = ["".join(c for c, _ in p[0]) for p in positions]
    assert len(lines) > 2
    assert " ".join(lines) == text
