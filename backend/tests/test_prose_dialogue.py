"""Lettering of prose dialogue: quoted speech, speakers, bubble heights."""
import time

import pytest

from backend.assembly import _make_bubble, build_page, parse_dialogue, split_dialogue
from backend.render import bubbles

CAST = ["Hellen", "Jack"]


@pytest.mark.parametrize("line, expected", [
    ("'Can I buy you a replacement? Or, better yet, a cookie?' Hellen asks with a soft smile.",
     [("Hellen", "Can I buy you a replacement?"), ("Hellen", "Or, better yet, a cookie?")]),
    ("‘Oh, shoot! I am *so* sorry!’ Hellen exclaims, her voice bright with genuine horror.",
     [("Hellen", "Oh, shoot!"), ("Hellen", "I am *so* sorry!")]),
    ("'It's... it's fine. Really. It's just coffee.' Jack murmurs, his voice rusty.",
     [("Jack", "It's... it's fine. Really. It's just coffee.")]),
    ("'Just coffee?' she says, her tone shifting to gentle disbelief.", [(None, "Just coffee?")]),
    ("'You’ve got that ‘I just sat in a circle’ look.' Hellen says without mockery.",
     [("Hellen", "You’ve got that ‘I just sat in a circle’ look.")]),
    ("'He said 'no way.' to me.' Jack says.", [("Jack", "He said 'no way.' to me.")]),
    ("'The divorce kind of change,' Jack says, the words strange on his tongue. 'Fifteen years.'",
     [("Jack", "The divorce kind of change."), ("Jack", "Fifteen years.")]),
    ("'I think,' Hellen says, 'we should go.'", [("Hellen", "I think, we should go.")]),
    ("Jack says: \"It's late.\"", [("Jack", "It's late.")]),
    ("“Wait… it’s you!” says Jack.", [("Jack", "Wait… it’s you!")]),
    ("'Hi,' Jack says. Hellen smiles. 'Hello.'", [("Jack", "Hi."), ("Hellen", "Hello.")]),
    # apostrophes are no closing quotes
    ("'It's four hours' sleep.' Jack sighs.", [("Jack", "It's four hours' sleep.")]),
    ("'Get 'em!' Jack yells.", [("Jack", "Get 'em!")]),
    ("'I'm just talkin', y'know?' he says.", [(None, "I'm just talkin', y'know?")]),
    # the speaker is not the person spoken to, and not guessed
    ("'Hi,' she says to Jack.", [(None, "Hi.")]),
    ("Jack and Hellen say, 'Cheers!'", [(None, "Cheers!")]),
    ("'No!' (whispered)", [(None, "No!")]),
    ("\"No\", she said. \"Never\".", [(None, "No."), (None, "Never.")]),
    ("\"Wow!\" Jack says, \"great\"!", [("Jack", "Wow!"), ("Jack", "great!")]),
    ("\"Hi,\" Jack says. \"Good evening, sir,\" the waiter replies.", [("Jack", "Hi."), (None, "Good evening, sir.")]),
    ("\"Hi,\" the waiter says as Jack smiles.", [(None, "Hi.")]),
    ("\"Hi!\" she says, and Jack laughs.", [(None, "Hi!")]),
    ("Jack listens to the waiter. \"Your table is ready.\"", [(None, "Your table is ready.")]),
    ("Smiling, Jack says: \"Hi.\"", [("Jack", "Hi.")]),
    ("\"Yes!\" Jack says, and Hellen replies, \"No!\"", [(None, "Yes!"), (None, "No!")]),
    ("\"Yes!\" Jack says as the waiter replies, \"Very good.\"", [(None, "Yes!"), (None, "Very good.")]),
    ("Jack turns as Hellen says, \"Hi!\"", [(None, "Hi!")]),
    ("\"Come here!\" Jack hears her say.", [(None, "Come here!")]),
    ("\"Hi!\" Jack smiles and says.", [("Jack", "Hi!")]),
    # nothing but speech in quotes
    ("'Can I? Yes!'", [(None, "Can I?"), (None, "Yes!")]),
])
def test_prose_line_yields_only_the_quoted_speech(line, expected):
    assert parse_dialogue(line, CAST) == expected


@pytest.mark.parametrize("line", [
    "It's fine. Rock 'n' roll, y'know.",
    "“Enjoy immediately.” We've failed.",
    "\"Too fast\" is the last thing we're doing.",
    "Which \"blue\" you mean when you say \"the blue one.\"",
    "That's your “I signed us up for something” voice.",
    "CAPTION: Chapter Three: \"THE THINGS WE DON'T SAY.\"",
    "TEXT: “That's the afternoon I remember.”",
    "\"Hello there, Jack says.",
    "Maya (O.S.): 'Come in.' she says.",
    "“别过来，”她喊道",
    # a quotation that can't be read, or possible speech outside quotes: keep all
    "'Can I buy you a drink.' Hellen asks. 'Sure' Jack says.",
    "\"I think...\" she says. \"Maybe~\"",
    "\"...\" Jack says. \"Hm.\"",
    "“Hello,” she says. “This goes on",
    "He's right. \"Get out.\" That's what they told her.",
    "Jack's mom: \"Hi.\"",
    "Voice on his radio: \"All units, respond.\"",
])
def test_other_lines_stay_as_they_are(line):
    assert parse_dialogue(line, CAST) == [(None, line)]
    assert split_dialogue(line) == [line]


@pytest.mark.parametrize("line", [
    "Hellen! The sign says: \"KEEP OUT!\" Stop!", "'Hi!' Hellen says. Don't go!",
    "\"Stop!\" Hellen! Don't!", "\"Hi!\" Jack: \"Yo!\"",
    "Remember what Jack said? \"Never again.\"",
])
def test_possible_speech_outside_quotes_is_not_lost(line):
    assert "".join(split_dialogue(line)) == line


def test_labelled_lines_keep_their_text():
    assert parse_dialogue("Jack: 'Hi.' (soft)\nHellen： Which “blue”?", CAST) == [
        ("Jack", "'Hi.' (soft)"), ("Hellen", "Which “blue”?")]


def test_plain_dialogue_splits_as_before():
    assert split_dialogue("别过来！你走吧……就这样。") == ["别过来！", "你走吧……", "就这样。"]
    assert split_dialogue("“别过来。”她喊道。") == ["“别过来。", "”她喊道。"]
    assert split_dialogue("Get away! I said no! Now! Go!") == ["Get away!", " I said no!", " Now! Go!"]


def test_bubble_cap_rejoins_a_quotation_first():
    assert parse_dialogue("'One! Two! Three!' Jack says.\n'Four.' Hellen says.", CAST) == [
        ("Jack", "One!"), ("Jack", "Two! Three!"), ("Hellen", "Four.")]
    four = "\n".join(f"'{w}.' {n} says." for w, n in
                     [("A", "Jack"), ("B", "Hellen"), ("C", "Jack"), ("D", "Hellen")])
    assert parse_dialogue(four, CAST) == [("Jack", "A."), ("Hellen", "B."), (None, "C. D.")]


def test_build_page_letters_prose_with_its_speaker():
    project = {"panels": [{"id": "p", "scene": "s", "characters": CAST, "image": "/api/assets/file/a",
                           "dialogue": "'Can I buy you a replacement? Or, better yet, a cookie?' "
                                       "Hellen asks with a soft smile."}]}
    page, _ = build_page({"template": {"kind": "rows", "rows": [1]}, "panel_ids": ["p"],
                          "bubbles": {"vertical": False}}, project)
    els = [e for e in page["elements"] if e["type"] == "bubble"]
    assert [e["text"] for e in els] == ["Can I buy you a replacement?", "Or, better yet, a cookie?"]
    assert all(e["speaker"] == "Hellen" and e["tailPosition"] == "top" for e in els)


PAGE = {"width": 600, "height": 900}
SLOT = {"x": 2, "y": 2, "width": 47, "height": 47}


@pytest.mark.parametrize("scale", [1, 2, 3])
@pytest.mark.parametrize("shot", [None, "close-up"])
@pytest.mark.parametrize("text", [
    "Sorry!", "Can I buy you a replacement?", "It's... it's fine. Really. It's just coffee.",
    "It’s the lifeblood of this place. I’ve just committed a cardinal sin.",
])
def test_horizontal_latin_bubble_holds_its_text_at_full_size(text, shot, scale):
    el = _make_bubble(text, SLOT, PAGE, {"vertical": False}, shot=shot)
    ew, eh = int(el["width"] / 100 * 600 * scale), int(el["height"] / 100 * 900 * scale)
    font = bubbles._fit_font_size(el, ew, eh, 10 * scale, False, float(scale))
    assert font.size == bubbles._styled(14 * scale, False).chain.size


def test_latin_bubble_is_not_sized_one_em_per_character():
    text = "It’s the lifeblood of this place. I’ve just committed a cardinal sin."
    el = _make_bubble(text, SLOT, PAGE, {"vertical": False})
    assert el["height"] * 9 < (-(-len(text) // 11) * 19.6 + 20) * 1.3


def test_long_latin_bubble_is_capped():
    el = _make_bubble("word " * 200, SLOT, PAGE, {"vertical": False})
    assert el["height"] == 40.0


def test_horizontal_cjk_bubble_size_is_unchanged():
    el = _make_bubble("明日午时若不下雨我便砸了你这卦摊", SLOT, PAGE, {"vertical": False})
    assert (el["width"], el["height"]) == (30.0, round((2 * 14 * 1.4 + 20) * 1.3 / 9, 2))


def test_hostile_input_stays_fast():
    start = time.monotonic()
    parse_dialogue("'Hi.' " + "()" * 900 + "x", CAST)
    parse_dialogue("'a " * 600, CAST)
    parse_dialogue("'a " * 20000, CAST)
    _make_bubble("word " * 50, SLOT, {"width": 10, "height": 10 ** 9}, {"vertical": False})
    _make_bubble("word " * 50, SLOT, {"width": 600, "height": 10 ** 9}, {"vertical": False})
    assert time.monotonic() - start < 5


# --- lines kept whole: the sentence splitter keeps closing quotes attached ---

@pytest.mark.parametrize("line,expected", [
    ('"Hi!" Jack: "Yo!"', [(None, '"Hi!"'), ("Jack", '"Yo!"')]),
    ('Jack: "Wait!"', [("Jack", '"Wait!"')]),
    ("Jack: 'Wait!'", [("Jack", "'Wait!'")]),
    ("Jack: “What?!”", [("Jack", "“What?!”")]),
    ("Jack: \"He yelled 'stop!'\" Then nothing.",
     [("Jack", "\"He yelled 'stop!'\""), (None, "Then nothing.")]),
    ('Jack: "Well…" Go!', [("Jack", '"Well…"'), (None, "Go!")]),
    ('Jack: "Hi!", she said.', [("Jack", '"Hi!", she said.')]),
    ('Jack: ("Wait!")', [("Jack", '("Wait!")')]),
    ('Jack: *"Wait!"*', [("Jack", '*"Wait!"*')]),
    ('Jack: "La la!"♪', [("Jack", '"La la!"♪')]),
    ('Jack: "Wait! "', [("Jack", '"Wait! "')]),
    ("Jack: Stop! 'Cause I said!", [("Jack", "Stop!"), (None, "'Cause I said!")]),
    ('Jack: Stop! "Now!"', [("Jack", "Stop!"), (None, '"Now!"')]),
])
def test_closing_quote_stays_with_its_sentence(line, expected):
    assert [(who, t.strip()) for who, t in parse_dialogue(line, CAST)] == expected


@pytest.mark.parametrize("line,expected", [
    ("Go! Now? Yes.", ["Go!", " Now?", " Yes."]),
    ("“你好！”他说。", ["“你好！", "”他说。"]),
    ('"Wait!" 你好', ['"Wait!', '" 你好']),
    ("La! ♪", ["La!", " ♪"]),
    ("「快跑！」", ["「快跑！", "」"]),
    ("Wait…… what", ["Wait……", " what"]),
])
def test_other_lines_split_as_before(line, expected):
    assert split_dialogue(line) == expected


def test_sentence_splitter_stays_fast():
    start = time.monotonic()
    for s in ("!" * 50000 + "x", "!\"" * 25000, "?!'\"" * 12000):
        split_dialogue(s)
    assert time.monotonic() - start < 5


@pytest.mark.parametrize("line,expected", [
    ("What?!", ["What?!"]),
    ("What?! No way!!", ["What?!", " No way!!"]),
    ("Stop!!! Now", ["Stop!!!", " Now"]),
    ("Wait…?! Go", ["Wait…?!", " Go"]),
    ("Huh?…! Go", ["Huh?…!", " Go"]),
    ('Jack: "Stop!!!!!!!!!!!!" Go!', ['Jack: "Stop!!!!!!!!!!!!"', " Go!"]),
    ("*What?! No!!* Go", ["*What?!", " No!!*", " Go"]),
    ('"What?!"!! Go', ['"What?!"!!', " Go"]),
    ("OK?! 好", ["OK?", "!", " 好"]),
    ("什么？！", ["什么？", "！"]),          # CJK splits as it always did
])
def test_punctuation_run_is_not_split(line, expected):
    assert split_dialogue(line) == expected
