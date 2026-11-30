"""Prose dialogue: "she says" is the one character of the panel it fits."""
import pytest

from backend.assembly import build_page, panel_dialogue
from backend.prompting import pronouns_for_panel

CAST = ["Hellen", "Jack"]
BOTH = {"she": "Hellen", "he": "Jack"}


def _who(line, pronouns=BOTH, cast=CAST):
    return [w for w, _, _ in panel_dialogue(line, cast, 9, pronouns)]


@pytest.mark.parametrize("line,who", [
    ("'Just coffee?' she says, her tone shifting to gentle disbelief.", ["Hellen"]),
    ("'Just coffee?' he asks.", ["Jack"]),
    ("She smiles. 'Just coffee?'", ["Hellen"]),
    ("'I think,' she says, 'we can.'", ["Hellen"]),
    ("Jack looks up. 'Yes,' she says.", ["Hellen"]),
    ("'Hi.' Hellen waves. 'Bye,' he says.", ["Hellen", "Jack"]),
    ("'Hi!' she says to the nurse.", ["Hellen"]),
    # somebody else may be meant
    ("The nurse smiles. 'Hi,' she says.", [None]),
    ("Hellen greets the nurse. 'Hi,' she says.", [None]),
    ("Hellen meets Paula. 'Hi,' she says.", [None]),
    ("'Hi,' they say.", [None]),
    ("'Hi,' she says, and he replies.", [None]),
    ("'Hi,' the woman says.", [None]),
])
def test_prose(line, who):
    assert _who(line) == who


def test_unclear_people_name_nobody():
    line = "'Just coffee?' she says."
    assert _who(line, None) == [None] and _who(line, {"he": "Jack"}) == [None]


@pytest.mark.parametrize("first", ["Nurse: Hello.", "'Hello.' the nurse says.", "[A nurse comes in]"])
def test_somebody_else_in_an_earlier_line(first):
    assert _who(f"{first}\n'Hi,' she says.")[-1] is None
    assert _who("Jack: Hello.\n'Hi,' she says.")[-1] == "Hellen"


@pytest.mark.parametrize("line", [
    "'Just coffee?' she says.", "She: Hi!", "He said: go!", "She says hi!", "\"Hi\" she: yo", "'Hi!' she's here.",
])
def test_the_lettered_text_never_depends_on_pronouns(line):
    assert [t for _, t, _ in panel_dialogue(line, CAST, 9, BOTH)] == [t for _, t, _ in panel_dialogue(line, CAST, 9)]


def _project(**blocks):
    return {"settings": {"characters": [{"name": n, "prompt_block": b} for n, b in blocks.items()]}}


@pytest.mark.parametrize("blocks,out", [
    ({"Xa": "1girl, solo, red hair", "Xb": "1boy, solo"}, {"she": "Xa", "he": "Xb"}),
    ({"Xa": "a tall woman", "Xb": "an old man"}, {"she": "Xa", "he": "Xb"}),
    ({"Xa": "1girl", "Xb": "1girl"}, {}),
    ({"Xa": "1girl", "Xb": "red hair"}, {}),
    ({"Xa": "1girl", "Xb": "1other"}, {}),
    ({"Xa": "1girl", "Xb": "a man and a woman"}, {}),
    ({"Xa": "1girl"}, {"she": "Xa"}),
])
def test_pronouns_for_panel(blocks, out):
    assert pronouns_for_panel(_project(**blocks), {"characters": [*blocks, next(iter(blocks)).lower()][: len(blocks)]}) == out


def test_pages_use_the_projects_characters():
    project = dict(_project(Xa="1girl", Xb="1boy"), panels=[
        {"id": "p", "scene": "s", "image": "x", "characters": ["Xa", "Xb"], "dialogue": "'Just coffee?' she says."}])
    slot = {"type": "image-slot", "x": 2, "y": 2, "width": 47, "height": 47}
    page, _ = build_page({"template": {"kind": "custom", "elements": [slot]}, "panel_ids": ["p"],
                          "bubbles": {"vertical": False}}, project)
    (b,) = [e for e in page["elements"] if e["type"] == "bubble"]
    assert b["speaker"] == "Xa" and b["text"] == "Just coffee?"
