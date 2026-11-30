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
    ("'Hi,' she says. 'How are you?'", ["Hellen", "Hellen"]),
    ("'Yes,' she smiles.", ["Hellen"]),
    ("She says, 'Hi.'", ["Hellen"]),
    ("'Hi,' says she.", ["Hellen"]),
    # a reaction is no attribution
    ("'Just coffee?' He nods.", [None]),
    ("'Just coffee?' He smiles.", [None]),
    ("'Here you go.' He takes the cup.", [None]),
    ("She smiles at him. 'You came.' He shrugs.", [None]),
    ("He looks up. 'Hi.' She smiles.", [None]),
    ("'Bye,' she says. 'Wait!' He runs.", ["Hellen", None]),
    ("'Go!' he is told.", [None]),
    ("'Sorry,' she lets him say.", [None]),
    ("She sees him say, 'No.'", [None]),
    # an answer
    ("He asks her name. 'Hellen.'", [None]),
    ("She offers coffee. 'Yes, please.'", [None]),
    ("He tells her to go. 'No.'", [None]),
    ("She calls his name. 'What?'", [None]),
    ("He interrupts. 'Hey!'", [None]),
    ("'What's your name?' he asks. 'Hellen.'", ["Jack", None]),
    ("'Coffee?' she offers. 'Please.'", ["Hellen", None]),
    ("'Why?' he asks. 'Because.'", ["Jack", None]),
    ("'Stop,' she says. 'Why?' 'Because,' he says.", ["Hellen", None, "Jack"]),
    ("'Hi,' she says as he leaves. 'Wait!'", ["Hellen", None]),
    ("'You,' she whispers. 'You came.'", ["Hellen", "Hellen"]),
    ("'Yes,' she said. 'And you?'", ["Hellen", "Hellen"]),
    ("'Yes,' she says softly. 'I do.'", ["Hellen", "Hellen"]),
    # two quotes side by side are two people
    ("'Want coffee?' 'Yes, please,' she says.", [None, "Hellen"]),
    ("'Yes,' she says. 'Want milk?' 'No.'", ["Hellen", None, None]),
    ("'Want coffee?' 'Yes, please,' Jack says.", [None, "Jack"]),
    # somebody else may be meant
    ("After a woman walks in, she says, 'Hi.'", [None]),
    ("Once Paula arrives, she says, 'Hi.'", [None]),
    ("The nurse turns, she says, 'Hi.'", [None]),
    ("Jack calls mom. 'Hello?' she answers.", [None]),
    ("'Mom?' he asks. 'Yes, dear?' she answers.", [None, None]),
    ("Two women walk in. 'Hi,' she says.", [None]),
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


@pytest.mark.parametrize("first", ["Nurse: Hello.", "'Hello.' the nurse says.", "[A nurse comes in]",
                                   "'Hi,' Jack says to the nurse.", "A nurse walks in.", "The nurse smiles.",
                                   "Paula: Hi", "Paula waves.", "Jack: Mom?"])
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
    ({"Xa": "mature woman with red hair"}, {"she": "Xa"}),
    ({"Xa": "woman"}, {"she": "Xa"}),
    *(({"Xa": b}, {}) for b in (
        "Secretly in love with a girl from school", "Protects the boy. Grey beard", "a soldier, carries a photo of his girl",
        "red hair, Spider-Man t-shirt", "Iron Man helmet, long dress", "a gentleman's daughter",
        "lady-killer with a moustache", "1boy, 1girl", "2girls", "1girl, his red coat")),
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


def test_the_library_is_read_once_per_page(monkeypatch):
    from backend import assembly
    reads = []
    monkeypatch.setattr(assembly, "resolve_blocks", lambda p: reads.append(1) or {"xa": "1girl", "xb": "1boy"})
    panels = [{"id": str(i), "scene": "s", "characters": ["Xa", "Xb"], "dialogue": "'Hi,' she says."} for i in range(4)]
    plain = [{"id": "p", "scene": "s", "characters": ["Xa"], "dialogue": "Xa: he said so"}]
    for ps, n in ((panels, 1), (plain, 0)):
        reads.clear()
        build_page({"template": {"kind": "builtin", "id": "manga-4"}, "panel_ids": [p["id"] for p in ps]}, {"panels": ps})
        assert len(reads) == n
