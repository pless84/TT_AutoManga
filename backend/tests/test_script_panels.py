"""A writer's script (PAGE / PANEL / VISUAL / NAME: lines, or the Markdown
layout) is read into storyboard panels one for one, without the LLM: the LLM
storyboard summarises a text into a handful of scenes (a 145-panel script came
back as 6), and a long script would not fit its reply anyway.

Run: python -m pytest backend/tests/test_script_panels.py -q
"""
import asyncio
import sys
from pathlib import Path

import httpx
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT.parent) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT.parent))

from backend.core import config, openai_client  # noqa: E402
from backend.core.openai_client import OpenAIClient  # noqa: E402
from backend.script_panels import script_panels  # noqa: E402

SCRIPT = """TITLE: THE ICE CAVE          ISSUE: #1          WRITER: Someone

CAST
- JADE (32, female, long black hair in a braid), a graphic designer.
- MAYA (35, female, honey-brown hair), a mountain guide.

PAGE 1 (3 Panels)
PANEL 1
VISUAL: WIDE, A modern apartment at night. JADE sits alone on a sofa, lit by a laptop.
CAPTION: JADE'S APARTMENT — 11:07 P.M.
SFX: (click of keyboard)

PANEL 2
VISUAL: CLOSE-UP on JADE'S face, lit by the screen.
CAPTION: (None)
JADE (THOUGHT): The pixels don't feel real anymore.

PANEL 3
VISUAL: MEDIUM, JADE at the window, phone in hand.
PHONE: where are you?
MAYA (O.S.): Next winter, same table.

PAGE 2 (1 Panel)
PANEL 1
VISUAL: EXTREME CLOSE-UP, MAYA'S eyes.
The snow behind her glows.
MAYA (SHOUT): Look ahead! Not at your feet!
JADE (O.S.): Okay!
"""


def test_one_panel_per_script_panel():
    assert script_panels(SCRIPT) == [
        {"scene": "A modern apartment at night. Jade sits alone on a sofa, lit by a laptop.",
         "characters": ["Jade"], "dialogue": "CAPTION: JADE'S APARTMENT — 11:07 P.M.", "shot": "wide"},
        {"scene": "Jade's face, lit by the screen.",
         "characters": ["Jade"], "dialogue": "Jade: The pixels don't feel real anymore.", "shot": "close-up"},
        {"scene": "Jade at the window, phone in hand.",
         "characters": ["Jade"], "dialogue": "Phone: where are you?\nMaya: Next winter, same table.",
         "shot": "medium"},
        {"scene": "Maya's eyes. The snow behind her glows.",
         "characters": ["Maya"], "dialogue": "Maya: Look ahead! Not at your feet!\nJade: Okay!",
         "shot": "extreme-close-up"},
    ]


def test_markdown_layout():
    md = """# Last Run

## Page 1

**Panel 1.** *Wide.* A cafe in the snow. **Jade** leans on the counter.

**JADE:** Next holiday, I'm coming back.

**Panel 2.** Close-up on Maya, smiling.

**MAYA (whisper):** I'll keep your slope ready.
"""
    assert script_panels(md) == [
        {"scene": "A cafe in the snow. Jade leans on the counter.", "characters": ["Jade"],
         "dialogue": "Jade: Next holiday, I'm coming back.", "shot": "wide"},
        {"scene": "Maya, smiling.", "characters": ["Maya"],
         "dialogue": "Maya: I'll keep your slope ready.", "shot": "close-up"},
    ]


def test_a_panel_without_a_visual_still_has_a_scene():
    panels = script_panels("PAGE 1\nPANEL 1\nJADE: Hi.\n")
    assert panels == [{"scene": "page 1, panel 1", "characters": ["Jade"], "dialogue": "Jade: Hi."}]


@pytest.mark.parametrize("text", [
    "Jade waves at Maya across the snowy cafe. 'Next winter,' she says.",
    "JADE: Hi.\nMAYA: Hello.",                       # dialogue, but no panels
    "",
])
def test_not_a_script(text):
    assert script_panels(text) is None


def test_storyboard_reads_a_script_without_the_llm(monkeypatch):
    monkeypatch.setattr(config.settings.api, "endpoint", "http://127.0.0.1:1234/v1")

    def no_http(**kw):
        raise AssertionError("the LLM was called")
    monkeypatch.setattr(openai_client.httpx, "AsyncClient", no_http)
    res = asyncio.run(OpenAIClient.for_request().generate_storyboard(SCRIPT, 3))
    assert res["source"] == "script" and len(res["panels"]) == 4


def test_storyboard_of_prose_still_asks_the_llm(monkeypatch):
    monkeypatch.setattr(config.settings.api, "endpoint", "http://127.0.0.1:1234/v1")
    calls = []

    async def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"panels": [{"scene": "x"}]}'}}]})
    real = httpx.AsyncClient
    monkeypatch.setattr(openai_client.httpx, "AsyncClient",
                        lambda **kw: real(transport=httpx.MockTransport(handler),
                                          **{k: v for k, v in kw.items() if k != "http2"}))
    res = asyncio.run(OpenAIClient.for_request().generate_storyboard("Jade waves at Maya.", 3))
    assert len(calls) == 1 and res["panels"][0]["scene"] == "x" and "source" not in res


def test_roles_screens_and_stage_directions():
    script = """PAGE 1
PANEL 1
VISUAL: WIDE, Maya opens her field guide. A former client waves from a laptop screen.
CLIENT (on screen): The offer still stands.
PHONE: (screen reads: "storm warning")
GUIDE (to Maya): Pressure's dropping.
"""
    assert script_panels(script) == [{
        "scene": 'Maya opens her field guide. A former client waves from a laptop screen. '
                 'screen reads: "storm warning"',
        "characters": ["Guide"],        # MAYA never speaks or appears in capitals here: not a known name
        "dialogue": "Client: The offer still stands.\nGuide: Pressure's dropping.",
        "shot": "wide"}]


def test_long_odd_lines_parse_in_linear_time():
    import time
    junk = ["(" + " " * 50000 + "x", "A" + " " * 50000 + "x", "A" * 50000 + "x", "JADE" + " (" * 20000]
    t = time.monotonic()
    script_panels("PAGE 1\nPANEL 1\nCAPTION: " + junk[0] + "\n" + "\n".join(junk))
    assert time.monotonic() - t < 1
