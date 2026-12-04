"""A writer's comic script read into storyboard panels, one per script panel.

The layout the story-writer prompt (docs/STORY_WRITER_PROMPT.md) asks for, and
its Markdown variant::

    PAGE 1 (4 Panels)              ## Page 1
    PANEL 1                        **Panel 1.** *Wide.* A cafe. **Jade** leans in.
    VISUAL: WIDE, A cafe. ...      **JADE:** Next holiday.
    CAPTION: THE CAFE — DAWN
    JADE (THOUGHT): Next holiday.
    MAYA (O.S.): Same table.
    SFX: CREAK

A panel becomes ``{scene, characters, dialogue, shot?}`` the way the Comics
importer writes them: ``scene`` is the VISUAL without its camera word (that
goes to ``shot``), ``dialogue`` has ``Name: line`` and ``CAPTION: text``
lines (balloon-style tags such as (THOUGHT) dropped; SFX are not dialogue),
and ``characters`` are the people seen in the panel: a cast name in the
VISUAL, or a speaker who isn't off-panel ((O.S.), (V.O.), (OFF)). An
off-panel speaker's line keeps its name label (page assembly letters it
without: assembly.panel_dialogue ``voices``).
"""
import re
from typing import Dict, List, Optional

_MD = re.compile(r"[*_`]+")
_PAGE = re.compile(r"^\s*(?:#{1,6}\s*)?page\s+(\d+)\b", re.IGNORECASE)
_PANEL = re.compile(r"^\s*(?:#{1,6}\s*)?panel\s+(\d+)\b(?!\s*=)\s*[.:)\-–—]?\s*(.*)$", re.IGNORECASE)
_VISUAL = re.compile(r"^(?:visuals?|art|description|action)\s*:\s*(.*)$", re.IGNORECASE)
_CAPTION = re.compile(r"^(?:caption|narration|narrator)(?:\s*\([^)]*\))?\s*:\s*(.*)$", re.IGNORECASE)
_SKIP = re.compile(r"^(?:sfx|fx|sound|text|sign|screen|note|notes|transition|title|issue|writer|artist)"
                   r"(?:\s*\([^)]*\))?\s*:", re.IGNORECASE)
# NAME (MOD): line, the name in capitals (or a cast name in any case)
_LINE = re.compile(r"^([A-Za-z][\w.'’-]*(?: [\w.'’-]+)*)(?:\s*\(([^)]{0,24})\))?\s*:\s*(.+)$")
# a voice from outside the picture: (O.S.), (V.O.), (OFF), (on screen), (phone), (radio), ...
_OFF = re.compile(r"\b(?:o\.?\s?s|v\.?\s?o|off(?:[- ]?(?:panel|screen))?|on[- ]?screen|screen|phone|radio|tv"
                  r"|intercom|recording|email|text|filtered|speaker)\b\.?", re.IGNORECASE)
_CAST = re.compile(r"^\s*[-*•]\s*([A-Z][A-Z .'’-]{0,23}?)\s*[(,:—–-]")
_NONE = re.compile(r"^\(?\s*(?:(?:none|n/?a|-+)\s*)?\)?\.?$", re.IGNORECASE)
_SHOT = re.compile(
    r"^(?:(extreme\s+close[\s-]?up|ecu|xcu)|(close[\s-]?up|cu)|(medium(?:\s+shot)?|mid(?:\s+shot)?)"
    r"|(wide(?:\s+shot)?|establishing(?:\s+shot)?|long\s+shot)|(splash(?:\s+(?:page|panel))?))\b"
    r"(?:\s+(?:on|of)\b)?\s*[,.:;\-–—]?\s*", re.IGNORECASE)
_SHOTS = ("extreme-close-up", "close-up", "medium", "wide", "splash")
# things that "speak" in a script without being people in the picture
_DEVICES = {"phone", "radio", "tv", "intercom", "speaker", "loudspeaker", "pa", "voicemail", "laptop",
            "computer", "notification", "email", "monitor", "text message", "message", "screen", "all", "crowd"}


def _display(name: str) -> str:
    """JADE -> Jade, MR. LEE -> Mr. Lee; a name written in mixed case is kept."""
    name = " ".join(name.split())
    if name != name.upper():
        return name
    return re.sub(r"[A-Z][A-Z'’]*", lambda m: m.group(0)[0] + m.group(0)[1:].lower(), name)


def _shot(scene: str):
    m = _SHOT.match(scene)
    if not m:
        return scene, None
    return scene[m.end():].strip(), _SHOTS[next(i for i, g in enumerate(m.groups()) if g)]


def script_panels(text: str) -> Optional[List[Dict]]:
    """The panels of a writer's script, or None when ``text`` is not one (no
    PANEL headings): a story for the LLM storyboard."""
    if not text or not text.strip():
        return None
    cast: Dict[str, str] = {}               # casefolded name -> display name
    panels: List[Dict] = []
    page = 0
    cur: Optional[Dict] = None

    def add_name(name: str) -> str:
        key = name.casefold()
        if key not in cast or cast[key] == cast[key].upper():
            cast[key] = _display(name)
        return cast[key]

    for raw in text.splitlines():
        line = _MD.sub("", raw).strip().lstrip(">").strip()
        if not line:
            continue
        m = _PAGE.match(line)
        if m and not _PANEL.match(line):
            page = int(m.group(1))
            continue
        m = _PANEL.match(line)
        if m:
            cur = {"page": page or 1, "n": int(m.group(1)), "scene": [], "lines": [], "seen": []}
            panels.append(cur)
            rest = m.group(2).strip()
            if rest and not re.match(r"^\(?\d+\s+panels?\)?$", rest, re.IGNORECASE):
                cur["scene"].append(rest)
            continue
        if cur is None:
            m = _CAST.match(raw)
            if m and m.group(1).strip().casefold() not in _DEVICES:
                add_name(m.group(1).strip())
            continue
        m = _VISUAL.match(line)
        if m:
            if m.group(1).strip():
                cur["scene"].append(m.group(1).strip())
            continue
        m = _CAPTION.match(line)
        if m:
            if not _NONE.match(m.group(1).strip()):
                cur["lines"].append(f"CAPTION: {m.group(1).strip()}")
            continue
        if _SKIP.match(line):
            continue
        m = _LINE.match(line)
        if m and len(m.group(1)) > 24:
            m = None
        if m and (m.group(1) == m.group(1).upper() or m.group(1).casefold() in cast):
            name, mods, said = m.group(1).strip(), m.group(2) or "", m.group(3).strip()
            if _NONE.match(said):
                continue
            if said.startswith("(") and said.endswith(")"):     # PHONE: (screen reads: "...")
                cur["scene"].append(said[1:-1].strip())
                continue
            device = name.casefold() in _DEVICES
            shown = _display(name) if device else add_name(name)
            cur["lines"].append(f"{shown}: {said}")
            if not device and not _OFF.search(mods):
                cur["seen"].append(shown)
            continue
        cur["scene"].append(line)       # more description

    if not panels:
        return None
    out = []
    for p in panels:
        scene, shot = _shot(" ".join(p["scene"]).strip())
        people = []
        for name in cast.values():
            # written as a name (MAYA, Maya), not as a word ("a field guide", "a former client")
            hit = re.search(rf"(?<![\w'’])(?:{re.escape(name.upper())}|{re.escape(name)})(?![a-z])", scene)
            if hit:
                people.append((hit.start(), name))
                if name != name.upper():       # JADE'S face -> Jade's face
                    scene = re.sub(rf"(?<![\w'’]){re.escape(name.upper())}(?:(['’])S)?(?![A-Za-z])",
                                   lambda m: name + (m.group(1) + "s" if m.group(1) else ""), scene)
        characters = [n for _, n in sorted(people)]
        characters += [n for n in dict.fromkeys(p["seen"]) if n not in characters]
        panel = {"scene": scene or f"page {p['page']}, panel {p['n']}", "characters": characters,
                 "dialogue": "\n".join(p["lines"])}
        if shot:
            panel["shot"] = shot
        out.append(panel)
    return out
