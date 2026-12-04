"""Page assembly for the agent pipeline: template → page, slot filling,
auto dialogue bubbles. Deterministic, no LLM calls (the agent writes the
story; this module only lays it out)."""
import functools
import hashlib
import json
import logging
import re
import threading
import time
import uuid
from collections import OrderedDict
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from . import face_avoid, tail_aim
from .prompting import pronouns_for_panel, resolve_blocks
from .prose_dialogue import line_brings_somebody, quoted_speech, sentences
from .render import bubbles
from .render.fonts import fonts_stamp
from .render.renderer import image_rects

logger = logging.getLogger(__name__)

ROW_BUCKET = 5.0    # % of page height; slots whose y falls in the same
                    # bucket are treated as one row for reading order

# "Name：台词" names the speaker when Name matches a panel character
# (prevents ordinary colons like "时间：下午" from being misread).
SPEAKER_RE = re.compile(r"^\s*([^:：\n]{1,24}?)\s*[:：]\s*(.+)$")

# Where a plain line splits into balloons: after sentence punctuation.
_BREAK = re.compile(r"(?<=[。！？!?])(?!…)|(?<=…)(?!…)")
# The same without CJK, after the whole run of punctuation (What?!) and with
# closing quotes kept on the sentence they end ("Wait!" is one balloon): a
# quote right after the punctuation closes.
_LATIN_BREAK = re.compile(
    r"(?<=[!?…])(?![!?…]|[\"'”’]{1,2}(?:[\s.,;:!?…—–)\]}*~♪-]|$))"
    r"|(?:(?<=[!?…][\"'”’])|(?<=[!?…][\"'”’]{2}))(?=\s|$)")
_QUOTE_ONLY = re.compile(r"[\s)\]}*~♪]*[\"'”’][\s\"'”’)\]}*~♪]*")


def _plain_pieces(seg: str) -> List[str]:
    """The balloon texts of a plain line; CJK lines split as they always did,
    except that a star closing *emphasis!* stays with its sentence."""
    cjk = bubbles.has_cjk(seg)
    out: List[str] = []
    open_ = False           # inside *emphasis that is not closed yet
    for p in (_BREAK if cjk else _LATIN_BREAK).split(seg):
        if out and open_ and p.startswith("*"):
            end = 1 + len(_AFTER_STAR.match(p, 1).group(0))
            out[-1] += p[:end]
            p, open_ = p[end:], False
        if out and not cjk and _QUOTE_ONLY.fullmatch(p):
            out[-1] += p        # "Wait! " : no balloon for the quote alone
        elif p.strip():
            out.append(p)
            if p.count("*") % 2:
                open_ = not open_ and _open_emphasis(p)
    return out


# what closes a sentence together with its star: *Wait!*, "*Wait!*" (*Wait!*)
_AFTER_STAR = re.compile(r"(?:[)\]}~♪.,;:…—–]|[\"'”’](?=[\s)\]}~♪.,;:…—–]|$)){0,4}")


def _open_emphasis(text: str) -> bool:
    """The text ends inside *emphasis that is not closed yet."""
    return text.count("*") % 2 == 1 and bool(_OPEN_STAR.match(text, text.rfind("*")))


def split_speaker(line, characters):
    """Split a dialogue line into (speaker-or-None, clean text)."""
    m = SPEAKER_RE.match(line)
    if m and characters:
        name = m.group(1).strip()
        for c in characters:
            if c and c.casefold() == name.casefold():
                return c, m.group(2).strip()
    return None, line


def parse_dialogue(text: str, characters: List[str] = (),
                   max_bubbles: int = 3) -> List[Tuple[Optional[str], str]]:
    """``(speaker or None, text)`` per bubble of a panel's dialogue.

    A prose line (``'Hi!' Jack says.``) yields only its quoted speech; other
    lines keep their text, split after sentence punctuation, with a
    ``Name: `` prefix read as the speaker. At most max_bubbles: pieces of the
    same quotation are rejoined first, then the overflow merges into the
    last. Ellipsis runs (……/...) only break at the END of the run (without CJK,
    so do ?! and !!!)."""
    return [(who, t) for who, t, _ in panel_dialogue(text, characters, max_bubbles)]


ANYONE = object()       # "nobody is named": in a panel with one character, theirs
# a caption line: lettered as a narration box, without its label
CAPTION_RE = re.compile(r"^\s*(?:caption|narration|narrator|旁白)\s*[:：]\s*(.*)$", re.IGNORECASE | re.DOTALL)
# a line a phone shows (a text message, an email): lettered as a message box
MESSAGE_RE = re.compile(r"^\s*(?:phone|text message|message|sms|e-?mail|notification|chat)\s*[:：]\s*(.*)$",
                        re.IGNORECASE | re.DOTALL)
# the message box: a narration box in the Comics importer's screen-text colours
MESSAGE_STYLE = {"backgroundColor": "#dff1ff", "borderColor": "#10233a", "textAlign": "left"}
_OTHER_VOICE = re.compile(r"^\s*[(（\[【<＜{]|[:：]")      # a label, a bracketed narration


def panel_dialogue(text: str, characters: List[str] = (),
                   max_bubbles: int = 3, pronouns: Optional[Dict[str, str]] = None,
                   voices: Sequence[str] = ()) -> List[tuple]:
    """parse_dialogue's balloons as ``(speaker, text, whose)``: ``whose`` is
    the character the balloon's tail belongs to (also when only the first
    balloon of a labelled line names them), ANYONE for a line that names
    nobody, None when it may be somebody else's (an unknown name, a caption,
    narration around a quote). ``pronouns``: see quoted_speech. ``voices``:
    people of the story who aren't in this panel; a ``Name: `` label of
    theirs (an off-panel line, (O.S.) in a script) is dropped from the
    balloon, which stays nobody's here."""
    return [(who, t, w) for who, t, w, _ in _panel_parts(text, characters, max_bubbles, pronouns, voices)]


def _panel_parts(text, characters, max_bubbles=3, pronouns=None, voices=()):
    """panel_dialogue's balloons as ``(speaker, text, whose, line)``:
    ``line`` is the index of the non-empty dialogue line the balloon comes
    from, None when it was merged from several."""
    characters = list(characters or [])
    parts = _dialogue_parts(text, characters, max_bubbles, pronouns)
    out: List[tuple] = []
    texts, last_line, whose = [], None, None
    for who, t, group, line, plain in parts:
        off = False
        if group is None:
            who, t = split_speaker(t, characters)
            if not who and voices:
                off, t = split_speaker(t, voices)
        if off:
            out.append((None, None))
            whose = None            # the rest of the line is theirs too, not this panel's
        elif who:
            out.append((who, who if line is not None else None))    # merged lines: several voices
            whose = who if plain else None          # what follows on a plain line is theirs too
        else:
            if line is None or group is not None or _OTHER_VOICE.search(t):
                whose = None
            elif line != last_line:
                whose = ANYONE if plain else None
            out.append((None, whose))
        last_line = line
        texts.append(t)
    texts = _paired_stars(texts, [(line, group) for _, _, group, line, _ in parts])
    return [(who, t, w, part[3]) for (who, w), t, part in zip(out, texts, parts)]


_OPEN_STAR = re.compile("(?<![0-9A-Za-zÀ-ɏ*])\\*(?=[^\\s*])")
_CLOSE_STAR = re.compile("(?<=[^\\s*])\\*(?![0-9A-Za-zÀ-ɏ*])")
_DOUBLE = re.compile("(?<![0-9A-Za-z\u00c0-\u024f*])(\\*{2,3})(?=[^\\s*])([^*\\n]*[^*\\s])\\1"
                     "(?![0-9A-Za-z\u00c0-\u024f*])")
_QUOTATION = re.compile(r"[\"“”«»「」『』]|(?:^|\s)['‘]|[.,!?…]['’]")
_ANY_PAIR = re.compile(r"\*([^*\n]+)\*")


def _paired_stars(texts: List[str], sources: List[tuple]) -> List[str]:
    """An emphasis that was split over several balloons of the same source
    (line, quotation), closed and reopened in each."""
    out = list(texts)
    open_ = False
    for i, t in enumerate(out):
        if open_:
            t = re.sub(r"^\s*", lambda m: m.group(0) + "*", t, count=1)
            open_ = False
        if _open_emphasis(t):
            same = [u for u, src in zip(out[i + 1:], sources[i + 1:]) if src == sources[i] and src[0] is not None]
            later = next((u for u in same if "*" in u), "")
            if later.count("*") % 2 and _CLOSE_STAR.match(later, later.find("*")):
                t, open_ = t + "*", True
        out[i] = t
    return out


def has_emphasis(text: str) -> bool:
    """Every starred pair in the text reads as emphasis (*so*), not as
    something else (2 * 3 * 4)."""
    pairs = list(_ANY_PAIR.finditer(text))
    return bool(pairs) and all(_OPEN_STAR.match(text, m.start()) and _CLOSE_STAR.match(text, m.end() - 1)
                               for m in pairs)


def split_dialogue(text: str, max_bubbles: int = 3) -> List[str]:
    """The bubble texts of a panel's dialogue, ``Name: `` prefixes kept (see
    parse_dialogue)."""
    return [part[1] for part in _dialogue_parts(text, [], max_bubbles)]


def _dialogue_parts(text, characters, max_bubbles, pronouns=None):
    """``(speaker, text, quotation number or None for a plain line, line
    number (None: merged from several), the line is plain: no quotes)``."""
    if not text or not text.strip():
        return []
    out: List[tuple] = []
    quotation = 0
    for n, seg in enumerate(s.strip() for s in re.split(r"[\n]+", text) if s.strip()):
        seg = _DOUBLE.sub(r"*\2*", seg)
        if CAPTION_RE.match(seg) or MESSAGE_RE.match(seg):     # one box, not a balloon per sentence
            if lettering(seg)[1]:
                out.append((None, seg, None, n, False))
            continue
        quoted = quoted_speech(seg, characters, pronouns)
        # somebody else comes in: a later "she" may be them
        if pronouns and (line_brings_somebody(seg, characters) or (
                any(who is None for who, _ in quoted) if quoted is not None else
                _OTHER_VOICE.search(seg) and split_speaker(seg, characters)[0] is None)):
            pronouns = None
        if quoted is not None:
            for who, speech in quoted:
                quotation += 1
                out.extend((who, s, quotation, n, False) for s in sentences(speech))
            continue
        plain = not _QUOTATION.search(seg)
        out.extend((None, p, None, n, plain) for p in _plain_pieces(seg))
    while len(out) > max_bubbles:
        i = next((i for i in range(len(out) - 1, 0, -1)
                  if out[i][2] is not None and out[i][2] == out[i - 1][2]), None)
        if i is None:
            break
        out[i - 1:i + 1] = [(out[i][0], f"{out[i - 1][1]} {out[i][1]}", *out[i][2:])]
    if len(out) > max_bubbles:
        tail = out[max_bubbles - 1:]
        who, merged, group, line, plain = tail[0]
        for w, t, g, n, _ in tail[1:]:
            merged += t if group is None and g is None else " " + t
            who = who if who == w else None
            group = g if group is None else group
            line = line if line == n else None
        out = out[:max_bubbles - 1] + [(who, merged, group, line, plain)]
    while len(out) < max_bubbles:       # room for more balloons: long ones split at full stops
        halves: Dict[int, Optional[Tuple[str, str]]] = {}
        others = set()          # lines a caption or an unknown name speaks: kept as they are
        for n, (_, t, group, line, plain) in enumerate(out):
            named, said = split_speaker(t, characters) if group is None else (None, t)
            if named:
                others.discard(line)
            elif group is None and _OTHER_VOICE.search(t):
                others.add(line)
            if group is not None or plain and line not in others:
                halves[n] = _halves(t, len(t) - len(said))
        n = max((n for n, h in halves.items() if h), key=lambda n: len(out[n][1]), default=None)
        if n is None:
            break
        who, _, *rest = out[n]
        out[n:n + 1] = [(who, t, *rest) for t in halves[n]]
    return out


# narration with a pronoun beside a quote
_SHE_SAYS = re.compile(r"(?:^|[\"”'’.!?…,]\s*)(?:\w+\s+)?(?:she|he)\b", re.I | re.M)


def _said(project: dict, panel: dict, blocks: Callable) -> List[tuple]:
    """panel_dialogue of a project's panel (after label_notes), each
    balloon with its type: ``(speaker, text, whose, bubbleType)``;
    ``blocks()``: resolve_blocks."""
    text, characters = panel.get("dialogue") or "", panel.get("characters") or []
    pronouns = None
    if any(q in text for q in "'\"‘“") and _SHE_SAYS.search(text):
        try:
            pronouns = pronouns_for_panel(project, panel, blocks())
        except Exception as e:      # odd character data
            logger.warning("pronouns not matched: %s", e)
    text, notes, named = label_notes(text, characters)
    here = {c.casefold() for c in characters if isinstance(c, str)}
    voices = _voices(project, characters) + [n for n in named if n.casefold() not in here]
    out = []
    for who, t, whose, line in _panel_parts(text, characters, pronouns=pronouns, voices=voices):
        note = notes[line] if line is not None else ""
        if note == "off":           # an off-panel voice: nobody's in this panel
            who, whose = None, None
        out.append((who, t, whose, note if note in ("thought", "whisper") else "speech"))
    return out


def _voices(project: dict, characters: List[str]) -> List[str]:
    """The project's people (its panels' characters and its character
    blocks) who aren't among ``characters``: see panel_dialogue."""
    here = {c.casefold() for c in characters if isinstance(c, str)}
    names = [c for p in project.get("panels") or [] for c in (p.get("characters") or [])]
    names += [c.get("name") for c in ((project.get("settings") or {}).get("characters") or [])
              if isinstance(c, dict)]
    return list(dict.fromkeys(n.strip() for n in names
                              if isinstance(n, str) and n.strip() and n.strip().casefold() not in here))


def block_reader(project: dict) -> Callable:
    """resolve_blocks, read at most once."""
    return functools.lru_cache(maxsize=1)(lambda: resolve_blocks(project))


def names_a_speaker(project: dict, panel: dict, blocks: Callable) -> bool:
    return any(said[0] for said in _said(project, panel, blocks))


LONG_LINE = 60          # characters; a longer balloon is split at a full stop
SHORT_HALF = 12         # but not into anything shorter than this ("Good.")
_FULL_STOP = re.compile(r"(?<=[^\s.])(?<!\.\.)\.[\"'”’)*]{0,3}\s+(?=[\"'“‘(*]{0,3}[A-ZÀ-Þ])")
_ABBREVIATION = re.compile(
    r"(?:^|[\s(\"'“‘*])(?:[A-Za-z]|(?:[A-Za-z]{1,3}\.)+[A-Za-z]{1,2}|Mr|Mrs|Ms|Mx|Messrs|Mme|Mlle|Msgr|Dr|Prof|St|Sr|Jr|"
    r"Lt|Col|Gen|Capt|Sgt|Cpl|Pvt|Maj|Cmdr|Cdr|Adm|Det|Insp|Supt|Gov|Sen|Rep|Pres|Sec|Rev|Hon|Fr|Mt|No|Nr|Vol|Ch|Ep|"
    r"Fig|Pt|Op|Dept|Est|vs|etc|approx|Inc|Ltd|Co|Corp|Ave|Blvd|Rd|ca|cf|al|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept?|Oct|Nov|"
    r"Dec|Mon|Tues?|Wed|Thurs?|Fri|Sat|Sun)$")      # as written: "in the sun." ends a sentence
_ABBREVIATION_CAPS = re.compile(_ABBREVIATION.pattern, re.I)


def _closed(text: str) -> bool:
    """No quote or bracket is left open at the end of the text."""
    singles = len(re.findall(r"(?:(?<=\s)|(?<=[(\"“])|^)['‘](?=\S)", text)) \
        - len(re.findall(r"(?<=[^\s\w])['’]|(?<=\w)['’](?![\w])", text))
    return text.count('"') % 2 == 0 and text.count("“") <= text.count("”") \
        and text.count("(") <= text.count(")") and text.count("[") <= text.count("]") and singles <= 0


def _halves(text: str, label: int = 0) -> Optional[Tuple[str, str]]:
    """A long balloon text (after ``label`` characters of "Name: ") split at
    the full stop that balances it best, or None."""
    if len(text) - label <= LONG_LINE or len(text) > 2000 or bubbles.has_cjk(text):
        return None
    abbreviation = _ABBREVIATION_CAPS if text[label:].isupper() else _ABBREVIATION
    best: Optional[Tuple[int, int]] = None
    for m in _FULL_STOP.finditer(text):
        before, after = text[label:m.end()], text[m.end():]
        if min(len(t.replace("*", "").strip()) for t in (before, after)) >= SHORT_HALF \
                and not abbreviation.search(text[max(0, m.start() - 20):m.start()]) and _closed(text[:m.end()]) \
                and (text.count("*") <= 2 or not _open_emphasis(before)):
            uneven = abs(m.end() * 2 - label - len(text))
            if best is None or uneven < best[0]:
                best = uneven, m.end()
    return (text[:best[1]].rstrip(), text[best[1]:]) if best else None


def classify_bubble(text: str) -> str:
    """Auto-assembled dialogue is a plain speech balloon, and a
    ``CAPTION: `` line a narration box (see caption_text). Shout stars and
    whisper dashes are deliberate stylistic accents — sprinkling them on
    every exclamation line devalues them; add them via an element PATCH on
    the few lines that truly carry the beat."""
    return "narration" if CAPTION_RE.match(text) else "speech"


# "Jade (thought): ..." : a speaker label with a note in brackets
_NOTED = re.compile(r"^\s*([^:：()（）\n]{1,24}?)\s*[(（]([^)）\n]{0,30})[)）]\s*[:：]\s*(.*)$", re.DOTALL)
_SFX_LINE = re.compile(r"^\s*(?:sfx|fx|sound(?:\s*effects?)?|効果音|音效)\s*(?:[(（][^)）]*[)）])?\s*[:：]", re.IGNORECASE)
_NOTE_KINDS = (("thought", re.compile(r"\bthought|\bthink|\binner|心声|内心", re.IGNORECASE)),
               ("whisper", re.compile(r"\bwhisper|\bmurmur|\bsotto|\bquiet|小声|耳语", re.IGNORECASE)),
               ("off", re.compile(r"^\s*(?:o\.?\s?s|v\.?\s?o|off(?:[- ]?(?:panel|screen))?|on[- ]?screen|phone|radio|tv"
                                  r"|intercom|recording|filtered|speaker|画外音?|旁白)\b\.?\s*$", re.IGNORECASE)))


def label_notes(text: str, characters: Sequence[str] = ()) -> Tuple[str, List[str], List[str]]:
    """A panel's dialogue with the notes taken out of its speaker labels
    (``Jade (thought): x`` -> ``Jade: x``) and its SFX lines left out (sound
    effects are not lettered in balloons), and per remaining non-empty line
    what its note says: ``thought`` or ``whisper`` (the balloon's type),
    ``off`` (an off-panel voice: (O.S.), (V.O.), ...) or ``""``. A label
    that is a character's own name (``Maya (younger)``) is not a note.
    Also returns the names that labels with a note gave: speakers even when
    they aren't the panel's characters."""
    names = {c.casefold() for c in characters if isinstance(c, str)}
    lines, notes, speakers = [], [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or _SFX_LINE.match(line):
            continue
        m = _NOTED.match(line)
        note = ""
        if m and f"{m.group(1).strip()} ({m.group(2).strip()})".casefold() not in names:
            note = next((kind for kind, rx in _NOTE_KINDS if rx.search(m.group(2))), "")
            line = f"{m.group(1).strip()}: {m.group(3).strip()}"
            speakers.append(m.group(1).strip())
        lines.append(line)
        notes.append(note)
    return "\n".join(lines), notes, list(dict.fromkeys(speakers))


# a phone's line that is a stage direction around the words: (screen reads: '...')
_SHOWN = re.compile(r"^[(（]\s*(?:(?:the\s+)?(?:screen|phone|display|message|text)\s+)?(?:reads|shows|says)?\s*[:：]?\s*"
                    r"[\"'“‘]?(.*?)[\"'”’]?\s*[)）]$", re.IGNORECASE | re.DOTALL)


def lettering(text: str) -> Tuple[str, str]:
    """``(kind, text)`` of a balloon text: ``narration`` for a caption,
    ``message`` for a phone's line (a narration box in MESSAGE_STYLE), each
    without its label; else ``speech`` and the text as it is."""
    for kind, rx in (("narration", CAPTION_RE), ("message", MESSAGE_RE)):
        m = rx.match(text)
        if m:
            said = m.group(1).strip()
            shown = _SHOWN.match(said) if kind == "message" else None
            return kind, (shown.group(1).strip() or said) if shown else said
    return "speech", text


def caption_text(text: str) -> Optional[str]:
    """The text of a ``CAPTION: `` (``NARRATION: ``, ``旁白：``) line, None
    for any other line."""
    m = CAPTION_RE.match(text)
    return m.group(1).strip() if m else None


def build_page(spec: dict, project: dict,
               faces_of: Optional[Callable] = None,
               people_of: Optional[Callable] = None,
               until: Optional[float] = None) -> Tuple[dict, List[str]]:
    """spec: {template, name, panel_ids, reading, bubbles, dynamic}.
    ``faces_of`` (image ref → faces.Faces or None) keeps auto balloons off
    faces; ``people_of`` (project, panel, faces → {casefolded name: face
    index} or None) aims their tails. Returns (page, warnings); does not
    persist. ``until`` (time.monotonic): panels after it get no balloons (for
    preparing pages that are built again)."""
    warnings: List[str] = []
    elements, width, height = _resolve_template(spec.get("template") or {}, warnings)
    page = {"id": uuid.uuid4().hex, "name": spec.get("name") or "page",
            "templateId": (spec.get("template") or {}).get("id", ""),
            "width": width, "height": height, "order": 0, "elements": elements}
    for i, el in enumerate(page["elements"]):
        el.setdefault("id", uuid.uuid4().hex)
        el["zIndex"] = i
        el.setdefault("locked", False)
        el.setdefault("visible", True)

    panels = {p.get("id"): p for p in project.get("panels", [])}
    blocks = block_reader(project)
    fonts = fonts_stamp()
    reading = spec.get("reading", "rtl")
    panel_ids = spec.get("panel_ids") or []

    # --- fill slots in reading order ---
    slots = [e for e in page["elements"] if e.get("type") == "image-slot"]
    slots.sort(key=lambda e: (round(e["y"] / ROW_BUCKET),
                              e["x"] if reading == "ltr" else -e["x"]))

    if spec.get("dynamic"):
        _apply_dynamic_corners([e for e in page["elements"]
                                if e.get("type") == "image-slot"])

    if len(panel_ids) > len(slots):
        warnings.append(f"{len(panel_ids) - len(slots)} panel(s) not placed: "
                        f"template has only {len(slots)} slots")
    for slot, pid in zip(slots, panel_ids):
        panel = panels.get(pid)
        if not panel:
            warnings.append(f"panel {pid} not found")
            continue
        if not panel.get("image"):
            warnings.append(f"panel {pid} has no image; slot kept empty")
            continue
        slot["type"] = "image"
        slot["src"] = panel["image"]

    # --- auto bubbles ---
    if (spec.get("bubbles") or {}).get("mode", "auto") != "none":
        opts = spec.get("bubbles") or {}
        z = max((e.get("zIndex", 0) for e in page["elements"]), default=0) + 1
        for slot, pid in zip(slots, panel_ids):
            panel = panels.get(pid)
            if not panel:
                continue
            if until is not None and time.monotonic() > until:
                break
            els, z = _letter_slot(project, panel, slot, page, opts, reading, blocks, fonts,
                                  faces_of, people_of, z)
            page["elements"].extend(els)
    page["reading"] = reading
    return page, warnings


def _letter_slot(project: dict, panel: dict, slot: dict, page: dict, opts: dict, reading: str,
                 blocks: Callable, fonts, faces_of: Optional[Callable], people_of: Optional[Callable],
                 z: int) -> Tuple[List[dict], int]:
    """A panel's auto balloons for its frame ``slot`` (marked ``auto``), with
    zIndex from ``z`` on; returns them and the next zIndex. Their tails are
    aimed against ``page``'s geometry; the caller adds them to the page."""
    said = _said(project, panel, blocks)
    parsed = [(who, t) for who, t, _, _ in said]
    speakers = list(dict.fromkeys(sp for sp, _ in parsed if sp))
    found, at = None, None
    if said and faces_of and slot["type"] == "image" and not slot.get("rotation"):
        try:
            found = faces_of(slot["src"])
            if found and people_of and opts.get("aimTails", True):
                at = _speaker_faces([whose for _, _, whose, _ in said], panel, people_of(project, panel, found))
        except Exception as e:
            logger.warning("speakers not looked for: %s", e)
    texts = [t for _, t in parsed]
    lettered = [lettering(t) for t in texts]
    # a caption or a phone's box, else the type the label's note asks for
    kinds = [k if k != "speech" else bt for (k, _), (_, _, _, bt) in zip(lettered, said)]
    texts = [t for _, t in lettered]
    els = _balloons(texts, slot, page, opts, reading, panel.get("shot"), found, at, fonts, kinds)
    out: List[dict] = []
    for (speaker, _, whose, _), el in zip(said, els):
        if el:
            speaker = speaker or (whose if isinstance(whose, str) else None)
            if speaker:
                el["speaker"] = speaker
                # two speakers in one panel: point each one's tail a
                # different way so the reader can tell them apart
                # (heuristic — PATCH tailPosition after preview if the
                # characters stand the other way around)
                if len(speakers) >= 2:
                    first = speakers[0]
                    el["tailPosition"] = "left" if speaker == first else "right"
            el["zIndex"] = z
            el["auto"] = True
            z += 1
            out.append(el)
    if at:
        try:
            _aim_tails(els, at, slot, page, found)
        except Exception as e:
            logger.warning("tails not aimed: %s", e)
    return out, z


RELETTER_OPTIONS = ("avoidFaces", "aimTails")


def image_key(url: str) -> str:
    """An image URL reduced for comparison, like the Storyboard's
    normalizeImageUrl: no origin, no ``w=`` thumbnail query. Data and blob
    URLs are compared as they are."""
    if re.match(r"(?i)(data|blob):", url):
        return url
    url = re.sub(r"(?i)^https?://[^/]+", "", url)
    path, sep, query = url.partition("?")
    if not sep:
        return path
    rest = "&".join(q for q in query.split("&") if q and q.split("=", 1)[0] != "w")
    return path + ("?" + rest if rest else "")


def _frame_sources(el: dict) -> List[str]:
    if el.get("type") == "image":
        return [s for s in (el.get("src"), el.get("originalSrc")) if isinstance(s, str) and s]
    if el.get("type") == "page-image":
        return [el["src"]] if isinstance(el.get("src"), str) and el["src"] else []
    return []


def page_panels(page: dict, project: dict) -> List[Tuple[dict, dict]]:
    """(frame, panel) for each project panel shown on ``page``: the frame is
    the image element (else page-image) whose src or originalSrc is the
    panel's picture; each panel and each frame at most once."""
    by_image: Dict[str, dict] = {}
    for panel in project.get("panels", []):
        if isinstance(panel.get("image"), str) and panel["image"]:
            by_image.setdefault(image_key(panel["image"]), panel)
    pairs: List[Tuple[dict, dict]] = []
    used = set()
    for kind in ("image", "page-image"):
        for el in page.get("elements", []):
            if el.get("type") != kind:
                continue
            for src in _frame_sources(el):
                panel = by_image.get(image_key(src))
                if panel is not None and id(panel) not in used:
                    used.add(id(panel))
                    pairs.append((el, panel))
                    break
    return pairs


def _row(el: dict) -> int:
    return round((el.get("y") or 0) / ROW_BUCKET)


def _infer_reading(pairs: List[Tuple[dict, dict]], project: dict) -> str:
    """rtl or ltr, from frames sharing a row: rtl when the earlier panel is
    on the right. No evidence: rtl (the builder's default)."""
    rank = {id(p): i for i, p in enumerate(project.get("panels", []))}
    votes = {"rtl": 0, "ltr": 0}
    for i, (a, pa) in enumerate(pairs):
        for b, pb in pairs[i + 1:]:
            if _row(a) != _row(b) or (a.get("x") or 0) == (b.get("x") or 0):
                continue
            first, second = (a, b) if rank[id(pa)] < rank[id(pb)] else (b, a)
            votes["rtl" if (first.get("x") or 0) > (second.get("x") or 0) else "ltr"] += 1
    return "ltr" if votes["ltr"] > votes["rtl"] else "rtl"


def _centre_in(el: dict, box: dict) -> bool:
    cx = (el.get("x") or 0) + (el.get("width") or 0) / 2
    cy = (el.get("y") or 0) + (el.get("height") or 0) / 2
    x, y = box.get("x") or 0, box.get("y") or 0
    return x <= cx <= x + (box.get("width") or 0) and y <= cy <= y + (box.get("height") or 0)


def reletter_page(page: dict, project: dict,
                  faces_of: Optional[Callable] = None,
                  people_of: Optional[Callable] = None,
                  opts: Optional[dict] = None) -> Tuple[dict, List[str]]:
    """Letter ``page`` (in place) again from its panels' current dialogue.
    Frames, pictures, text/SFX and page-images stay as they are; the auto
    balloons (``auto: true``; on a page without any such mark, every balloon
    centred in a frame showing a panel) are replaced by new ones placed like
    build_page places them. A frame showing no panel keeps its balloons.
    ``opts``: avoidFaces / aimTails (default on). Returns (page, warnings)."""
    opts = dict(opts or {})
    bad = [k for k in opts if k not in RELETTER_OPTIONS]
    if bad:
        raise ValueError(f"unknown bubble option(s): {', '.join(sorted(bad))}")
    if any(not isinstance(v, bool) for v in opts.values()):
        raise ValueError("avoidFaces and aimTails must be true or false")
    warnings: List[str] = []
    elements = page.setdefault("elements", [])
    pairs = page_panels(page, project)
    reading = page.get("reading") if page.get("reading") in ("rtl", "ltr") else _infer_reading(pairs, project)
    page["reading"] = reading
    matched = [frame for frame, _ in pairs]
    unmatched = [el for el in elements if el.get("type") == "image" and _frame_sources(el)
                 and all(el is not f for f in matched)]
    if unmatched:
        warnings.append(f"{len(unmatched)} frame(s) without a matching panel: their balloons are kept")

    marked = any(el.get("type") == "bubble" and el.get("auto") is True for el in elements)

    def stale(el: dict) -> bool:
        if el.get("type") != "bubble":
            return False
        if marked:      # a balloon of a frame that shows no panel stays
            return el.get("auto") is True and (any(_centre_in(el, f) for f in matched)
                                               or not any(_centre_in(el, f) for f in unmatched))
        return any(_centre_in(el, f) for f in matched)

    replaced = [el for el in elements if stale(el)]
    page["elements"] = elements = [el for el in elements if not stale(el)]
    # letter like the balloons being replaced (a page built with vertical:
    # false or its own fontSize); with none, vertical only for CJK dialogue
    if replaced:
        vertical = sum(el.get("direction") == "vertical" for el in replaced) * 2 > len(replaced)
        sizes = [el["fontSize"] for el in replaced if isinstance(el.get("fontSize"), (int, float))]
    else:
        vertical = any(bubbles.has_cjk(p.get("dialogue") or "") for _, p in pairs)
        sizes = []
    opts = dict(opts, vertical=vertical, fontSize=max(sizes) if sizes else 14)
    pairs.sort(key=lambda fp: (_row(fp[0]), (fp[0].get("x") or 0) if reading == "ltr" else -(fp[0].get("x") or 0)))
    blocks = block_reader(project)
    fonts = fonts_stamp()
    z = max((e.get("zIndex", 0) for e in elements), default=0) + 1
    for frame, panel in pairs:
        # faces belong to the panel's picture: a frame showing another file
        # (a crop whose originalSrc is the picture) is lettered without them
        own = image_key(frame.get("src") or "") == image_key(panel["image"])
        els, z = _letter_slot(project, panel, dict(frame, src=panel["image"]), page, opts, reading, blocks, fonts,
                              faces_of if own else None, people_of, z)
        if not els:
            warnings.append(f"panel {panel.get('id')}: no dialogue")
        elements.extend(els)
    if not pairs:
        warnings.append("no frame on this page shows a storyboard panel")
    return page, warnings


_placed: "OrderedDict[str, List[dict]]" = OrderedDict()     # what goes into placing a panel's balloons → them
_placed_lock = threading.Lock()
MAX_PLACED = 4096
_NOT_GEOMETRY = ("id", "src", "originalSrc", "zIndex", "locked", "visible", "label")


def _balloons(texts: List[str], slot: dict, page: dict, opts: dict, reading: str, shot: Optional[str],
              faces, at: Optional[List[Optional[int]]], fonts, kinds: Optional[List[str]] = None) -> List[dict]:
    """A panel's balloons, placed (``kinds``: their bubbleType, default
    speech). Remembered by everything that decides
    where they go, so a page built before the project lock (see
    faces.detect_first) costs next to nothing under it."""
    if not texts:
        return []
    avoid = bool(faces and opts.get("avoidFaces", True))
    kinds = kinds or ["speech"] * len(texts)
    blob = json.dumps([texts, kinds, {k: v for k, v in slot.items() if k not in _NOT_GEOMETRY}, page["width"], page["height"],
                       opts, reading, shot, faces if avoid else None, at if avoid else None, fonts],
                      sort_keys=True, default=repr)
    key = hashlib.sha256(blob.encode("utf-8", "surrogatepass")).hexdigest()
    with _placed_lock:
        known = _placed.get(key)
        if known is not None:
            _placed.move_to_end(key)
    if known is None:
        els = [_make_bubble(t, slot, page, opts, shot=shot, kind=k) for t, k in zip(texts, kinds)]
        _place_bubbles(els, slot, page, opts, reading, shot)
        if avoid:
            try:
                _avoid_faces(els, slot, page, opts, reading, shot, faces, at)
            except Exception as e:      # odd template data: keep the plain placement
                logger.warning("balloons not moved off faces: %s", e)
        known = [dict(el) for el in els]
        if sum(len(t) for t in texts) <= MAX_FIT_CHARS:     # about 1-5 KB each
            with _placed_lock:
                _placed[key] = known
                while len(_placed) > MAX_PLACED:
                    _placed.popitem(last=False)
    return [dict(el, id=uuid.uuid4().hex) for el in known]


def _apply_dynamic_corners(slots: List[dict]) -> None:
    """Cinematic lean as ONE deliberate gesture, not per-slot randomness:
    every non-hero slot gets the same mild keystone (top corners inset by the
    same amount), so the page reads as a single camera tilt. Note a data-model
    limit: corner values are 0-100 % of each element's own box, so slanted
    edges shared between two frames can never stay perfectly parallel — for
    truly parallel dividers use rectangular templates (the novelai-style
    'dividers are uniform lines' look) or set corners by hand on frames whose
    ART has a matching perspective. Slant serves the content, never the
    reverse. The hero (largest area) stays rectangular."""
    if not slots:
        return
    d = 2.5
    pattern = {"tl": (d, 0), "tr": (100 - d, 0),
               "br": (100, 100), "bl": (0, 100)}
    hero = max(slots, key=lambda e: e["width"] * e["height"])
    for slot in slots:
        if slot is hero or slot.get("corners"):
            continue
        slot["corners"] = {k: {"x": v[0], "y": v[1]} for k, v in pattern.items()}


def _make_bubble(text: str, slot: dict, page: dict, opts: dict,
                 shot: str = None, width: float = None, kind: Optional[str] = None) -> dict:
    """One balloon sized for its text; build_page moves it into place with
    _place_bubbles. ``width`` (% of the page) widens horizontal text;
    ``kind``: its bubbleType (default: classify_bubble)."""
    fs = opts.get("fontSize", 14)
    pad = 10
    fw, fh = slot["width"], slot["height"]
    vertical = bool(opts.get("vertical", True))
    bt = "narration" if kind == "message" else kind or classify_bubble(text)
    close = shot in ("close-up", "extreme-close-up")
    if vertical:
        # Vertical layout: tight columns run top-to-bottom, right-to-left.
        # Metrics mirror render/vtext.py (CHAR_ADV 1.06 / COL_ADV 1.14) so the
        # box the assembler picks matches what the renderer actually draws.
        # Lettering floor: every column must carry >=5 glyphs, so the column
        # count is floor(n/5) (capped at 4) and the box is sized to hold the
        # resulting per-column length whole. Close-ups get a shorter balloon
        # (half slot height) so it doesn't cover the face filling the frame.
        from .render.vtext import CHAR_ADV, COL_ADV
        n = len(text)
        # close-ups stay slimmer (max 2 columns) so the balloon doesn't cover
        # the face that fills the frame; normal panels cap at 4 columns
        n_cols = max(1, min(n // 5, 2 if close else 4))
        chars_per_col = max(2, -(-n // n_cols))
        bh_px = min(chars_per_col * fs * CHAR_ADV + 2 * pad,
                    fh * page["height"] * (0.5 if close else 0.9))
        col_cap = max(1, int((bh_px - 2 * pad) // (fs * CHAR_ADV)))
        n_cols = max(1, -(-n // col_cap))
        bw_px = n_cols * fs * COL_ADV + 2 * pad
    else:
        # Horizontal: CJK in rows of one-em chars; Latin text wraps at words,
        # so its height comes from the renderer's own wrapping (below).
        bw_px = min(fw * page["width"] * 0.8, 0.30 * page["width"]) if width is None \
            else width / 100 * page["width"]
        cpl = max(4, int((bw_px - 2 * pad) / max(1.0, fs)))
        n_lines = -(-len(text) // cpl)                 # ceil
        bh_px = n_lines * fs * 1.4 + 2 * pad
    # Assembled bubbles are sized tight to the text block; ellipse/star shapes
    # need headroom or the renderer's shape-fit check would shrink the font.
    # shout stays for balloons given that type via PATCH later — assembly
    # itself emits speech, and narration for caption lines.
    headroom = {"shout": 1.45, "narration": 1.05}.get(bt, 1.3)
    bh_px *= headroom
    if vertical:
        bw_px *= headroom
    # close-ups have no room for wide balloons
    width_cap = fw * (0.6 if shot in ("close-up", "extreme-close-up") else 1 - 2 * PANEL_MARGIN)
    bw = min(bw_px / page["width"] * 100, width_cap)
    if not vertical and not bubbles.has_cjk(text):
        bh_px = _latin_height(text, bt, bw / 100 * page["width"], fs, pad, headroom,
                              0.40 * page["height"])
    bh = min(bh_px / page["height"] * 100, 40.0)
    # tailPosition quirk (frontend parity): 'top' renders a triangle BELOW the
    # bubble's bottom edge pointing down — toward the character in the panel.
    made = {"id": uuid.uuid4().hex, "type": "bubble",
            "bubbleType": bt, "text": text,
            "direction": "vertical" if vertical else "horizontal",
            "fontSize": fs, "backgroundColor": "#ffffff", "borderColor": "#000000",
            "tailPosition": "top",
            "x": slot["x"], "y": slot["y"],
            "width": round(bw, 2), "height": round(bh, 2),
            "rotation": 0, "locked": False, "visible": True}
    if kind == "message":
        made.update(MESSAGE_STYLE)
    if has_emphasis(text):
        made["markup"] = "stars"
    return made


PANEL_MARGIN = 0.05     # balloons keep this fraction of the panel clear on every side
BUBBLE_GAP = 2.0        # % of the page between balloons of one panel
TAIL = 0.15             # height of a balloon's tail, of its shorter side (draw_bubble: 0.12 * 1.2)
SQUEEZE = (1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3)   # heights tried, of the full one
MAX_FIT_CHARS = 2000    # longer dialogue of one panel is not fitted (slow, and hopeless)
MIN_ROOM = 20.0         # % of the page: a panel (mostly) off the page still gets this much width


def _place_bubbles(els: List[dict], slot: dict, page: dict, opts: dict, reading: str,
                   shot: str = None) -> None:
    """Place one panel's balloons (in place) inside the panel, not overlapping
    each other: stacked in a zigzag if they fit, else side by side in rows,
    else (horizontal text) widened, else squeezed as far as the renderer can
    still fit the text. What doesn't fit then spills over the panel's edge: a
    spilled balloon is better than lost words."""
    if not els:
        return
    ix, iy = slot["width"] * PANEL_MARGIN, slot["height"] * PANEL_MARGIN
    left, right = max(1.0, slot["x"] + ix), min(99.0, slot["x"] + slot["width"] - ix)
    top, bottom = max(1.0, slot["y"] + iy), min(99.0, slot["y"] + slot["height"] - iy)
    need_w = min(MIN_ROOM, max(el["width"] for el in els))
    if right - left < need_w:
        left = max(1.0, min(left, 99.0 - need_w))
        right = left + need_w
    room_w, room_h = right - left, max(0.0, bottom - top)

    def needs(rows, gap):
        # the last row's tails hang below it: they may use the bottom margin
        tail = max(TAIL * min(el["width"] / 100 * page["width"], el["height"] / 100 * page["height"])
                   for el in rows[-1]) / page["height"] * 100
        return sum(max(el["height"] for el in row) for row in rows) \
            + gap * (len(rows) - 1) + max(0.0, tail - iy)

    def widened():
        wide = [dict(el, **{k: w[k] for k in ("width", "height")}) for el, w in
                ((el, _make_bubble(el["text"], slot, page, opts, width=room_w, kind=el["bubbleType"])) for el in els)]
        for el in wide:
            el["width"] = round(min(el["width"], room_w), 2)
        return wide

    for el in els:
        if el["width"] > room_w:
            if el["direction"] == "horizontal":
                el["height"] = _make_bubble(el["text"], slot, page, opts, width=room_w, kind=el["bubbleType"])["height"]
            el["width"] = round(room_w, 2)

    horizontal = els[0]["direction"] == "horizontal"
    close = shot in ("close-up", "extreme-close-up")
    gap, rows = BUBBLE_GAP, [[el] for el in els]
    if needs(rows, gap) > room_h:
        rows = _shelves(els, room_w)
    if needs(rows, gap) > room_h > 0 and sum(len(el["text"]) for el in els) <= MAX_FIT_CHARS:
        layouts = [rows]
        if horizontal:
            wide = [[el] for el in widened()]
            # a close-up's balloon stays slim (it would cover the face) unless it must grow
            if not close and needs(wide, gap) <= room_h and _unfit(wide, page) <= _unfit(rows, page):
                rows, layouts = wide, []
            else:
                layouts.append(wide)
        if layouts:
            gap = 0.5
            tried = []
            for layout in layouts:
                small = _squeeze(layout, lambda rs: needs(rs, gap), room_h, page)
                score = (_unfit(small, page), max(0.0, needs(small, gap) - room_h))
                tried.append((score, -min(_fitted_size(el, page) or 0 for row in small for el in row), small))
                if close and score == (0, 0.0):
                    break
            rows = min(tried, key=lambda t: t[:2])[2]
        for el, placed in zip(els, (el for row in rows for el in row)):
            if placed is not el:
                el.update(placed)
        it = iter(els)
        rows = [[next(it) for _ in row] for row in rows]

    y = max(1.0, min(top, 99.0 - needs(rows, gap)))
    for n, row in enumerate(rows):
        if len(row) == 1:
            el = row[0]
            # zigzag: every other balloon of a stack moves right
            x = left + (n % 2) * (el["width"] + 1.0) if len(rows) > 1 else left
            el["x"] = round(max(left, min(x, right - el["width"])), 2)
            el["y"] = round(y, 2)
        else:
            x = left
            for el in (row if reading == "ltr" else row[::-1]):
                el["x"], el["y"] = round(x, 2), round(y, 2)
                x += el["width"] + 1.0
        y += max(el["height"] for el in row) + gap
    for el in els:          # a stack taller than the page overlaps itself rather than leave it
        el["y"] = max(1.0, round(min(el["y"], 99.0 - el["height"]), 2))


def _indexed_face_boxes(slot: dict, page: dict, faces) -> Dict[int, tuple]:
    """Face boxes of a slot's picture in % of the page, cut to the slot, by
    their index in ``faces.boxes`` (faces outside the slot are left out)."""
    ew, eh = slot["width"] / 100 * page["width"], slot["height"] / 100 * page["height"]
    if ew <= 0 or eh <= 0 or not faces.width or not faces.height:
        return {}
    (sx, sy, sw, sh), (dx, dy, dw, dh) = image_rects(slot, ew, eh, faces.width, faces.height)
    if sw <= 0 or sh <= 0:
        return {}
    out = {}
    for i, (x0, y0, x1, y1) in enumerate(faces.boxes):
        px = [(dx + (x * faces.width - sx) / sw * dw) / ew for x in (x0, x1)]
        py = [(dy + (y * faces.height - sy) / sh * dh) / eh for y in (y0, y1)]
        a, b = max(0.0, px[0]), min(1.0, px[1])
        c, d = max(0.0, py[0]), min(1.0, py[1])
        if b > a and d > c:
            out[i] = (slot["x"] + a * slot["width"], slot["y"] + c * slot["height"],
                      slot["x"] + b * slot["width"], slot["y"] + d * slot["height"])
    return out


def _face_boxes(slot: dict, page: dict, faces) -> List[tuple]:
    return list(_indexed_face_boxes(slot, page, faces).values())


def _speaker_faces(whose: list, panel: dict, people: Optional[dict]) -> Optional[List[Optional[int]]]:
    """Each balloon's speaker (``whose``: see panel_dialogue) as an index in
    the picture's faces, -1 for somebody who was looked for and is not in it,
    None for an unknown one; None when nobody was recognised. A line naming
    nobody, in a panel with one character, is that character's."""
    if not people:
        return None
    names = {str(c).strip().casefold() for c in panel.get("characters") or [] if str(c).strip()}
    sole = next(iter(names)) if len(names) == 1 else None
    at: List[Optional[int]] = []
    for speaker in whose:
        who = sole if speaker is ANYONE else speaker.strip().casefold() if speaker else None
        at.append(None if who is None else people.get(who, -1))
    return at


def _tail_room(slot: dict) -> tuple:
    mx, my = slot["width"] * FACE_MARGIN / 2, slot["height"] * FACE_MARGIN / 2
    return (max(0.0, slot["x"] + mx), max(0.0, slot["y"] + my),
            min(100.0, slot["x"] + slot["width"] - mx), min(100.0, slot["y"] + slot["height"] - my))


def _aim_tails(els: List[dict], at: List[Optional[int]], slot: dict, page: dict, faces) -> None:
    """Point the tails of a panel's balloons at their speakers' faces (``at``:
    see _speaker_faces)."""
    tail_aim.aim(els, at, _indexed_face_boxes(slot, page, faces), _tail_room(slot), page)


FACE_MARGIN = 0.025     # balloons dodging a face may come this close to the panel's edge
SMALL_TEXT = 12.0      # cost of shrinking text away, where hiding a whole main face costs 100
FACE_SHAPES = ((1.0, 0.75), (0.85, 0.6), (0.85, 0.75), (0.85, 1.0))    # (font, width) tried, of the normal ones


def _avoid_faces(els: List[dict], slot: dict, page: dict, opts: dict, reading: str,
                 shot: Optional[str], faces, at: Optional[List[Optional[int]]] = None) -> None:
    """Move (and reshape) a panel's placed balloons (in place) off its faces,
    and near their speakers' (``at``: see _speaker_faces)."""
    indexed = _indexed_face_boxes(slot, page, faces) if faces else {}
    boxes, order = list(indexed.values()), list(indexed)
    if not boxes or sum(len(el["text"]) for el in els) > MAX_FIT_CHARS:
        return
    marked = face_avoid.make_faces(boxes)
    own = [order.index(i) if i in indexed else None for i in at or []]
    near = any(i is not None for i in own)
    if not near and not any(face_avoid.covered(el, marked, page) for el in els):
        return
    mx, my = slot["width"] * FACE_MARGIN, slot["height"] * FACE_MARGIN
    room = (max(1.0, slot["x"] + mx), max(1.0, slot["y"] + my),
            min(99.0, slot["x"] + slot["width"] - mx), min(99.0, slot["y"] + slot["height"] - my))
    room_w = room[2] - room[0]
    shapes = []
    for el in els:
        keys = ("width", "height", "fontSize")
        fs = opts.get("fontSize", 14)
        if fs <= 0:
            return
        options = [(SMALL_TEXT * (1 - (_fitted_size(el, page) or fs) / fs), {k: el[k] for k in keys})]
        for font, width in FACE_SHAPES:
            size = fs if font == 1 else max(min(9, fs), min(fs, round(fs * font)))
            wide = el["width"] * width if width < 1 else room_w
            made = _make_bubble(el["text"], slot, page, dict(opts, fontSize=size), shot=shot,
                                width=wide if el["direction"] == "horizontal" else None, kind=el["bubbleType"])
            made["width"] = min(made["width"], room_w)
            drawn = _fitted_size(made, page) if made["width"] >= 8 else None
            if drawn is not None:
                if drawn < size:        # store the size it is drawn at, for the editor
                    stored = dict(made, fontSize=int(drawn))
                    if _fitted_size(stored, page) != stored["fontSize"]:
                        continue
                    made, drawn = stored, stored["fontSize"]
                options.append((SMALL_TEXT * (1 - drawn / fs) + 0.5, {k: made[k] for k in keys}))
        shapes.append(options)

    def untailed(balloons: List[dict]) -> int:
        trial = [dict(b) for b in balloons]
        _aim_tails(trial, at, slot, page, faces)
        return sum("tailTip" not in b for b, i in zip(trial, at) if i in indexed)

    placed = face_avoid.arrange(els, shapes, marked, room, page, reading)
    if near:        # from there: nearer to the speakers, hiding no more of the faces
        start = placed or els
        shapes = [[(0.0, {k: el[k] for k in ("width", "height", "fontSize")})]
                  + [(4 * cost, shape) for cost, shape in options] for el, options in zip(start, shapes)]
        placed = face_avoid.arrange(start, shapes, marked, room, page, reading, own, untailed) or placed
    for el, new in zip(els, placed or ()):
        el.update({k: (round(v, 2) if isinstance(v, float) else v) for k, v in new.items()})


def _fitted_size(el: dict, page: dict) -> Optional[float]:
    """The font size (1x px) at which the renderer draws a balloon's whole
    text inside its shape at 1-3x scale; None when it can't."""
    sizes = []
    for k in (1, 2, 3):
        ew = int(el["width"] / 100 * page["width"] * k)
        eh = int(el["height"] / 100 * page["height"] * k)
        size = bubbles.fitted_font_size(el, ew, eh, k)
        if size is None:
            return None
        sizes.append(size / k)
    return min(sizes)


def _unfit(rows: List[List[dict]], page: dict) -> int:
    return sum(_fitted_size(el, page) is None for row in rows for el in row)


def _squeezed(el: dict, full: dict, ratio: float, page: dict) -> dict:
    """``full`` at ``ratio`` of its height if its text fits there, else ``el``."""
    small = dict(full, height=round(full["height"] * ratio, 2))
    size = _fitted_size(small, page)
    if size is None:
        return el
    # store the size it is drawn at, for the editor (which doesn't shrink text),
    # unless the renderer would shrink it again from there
    stored = dict(small, fontSize=min(full["fontSize"], int(size)))
    return stored if _fitted_size(stored, page) == stored["fontSize"] else small


def _squeeze(rows, needs, room_h: float, page: dict) -> List[List[dict]]:
    """Copies of the rows' balloons, as little squeezed as makes them fit the
    room, and never past the point where their text still fits; a squeezed
    balloon's fontSize is the size it is drawn at."""
    current = rows
    best = rows
    for r in SQUEEZE:
        if r < 1:
            current = [[_squeezed(el, full, r, page) for el, full in zip(row, full_row)]
                       for row, full_row in zip(current, rows)]
        if needs(current) < needs(best):
            best = current
        if needs(current) <= room_h:
            break
    return best


def _shelves(els: List[dict], room_w: float) -> List[List[dict]]:
    """Balloons in order, as many side by side per row as fit."""
    rows: List[List[dict]] = []
    used = 0.0
    for el in els:
        if rows and used + 1.0 + el["width"] <= room_w:
            rows[-1].append(el)
            used += 1.0 + el["width"]
        else:
            rows.append([el])
            used = el["width"]
    return rows


def _latin_height(text: str, bt: str, bw_px: float, fs: float, pad: int,
                  headroom: float, cap: float) -> float:
    """Height (1x px) for word-wrapped text: its lines plus headroom, grown
    until the renderer's fit check passes at the requested font size, at 1-3x
    render scale (at most `cap`; the renderer shrinks the font beyond that)."""
    em = None
    if has_emphasis(text):
        text, em = bubbles.parse_stars(text)
    layouts = []        # (scale, width, extents around y = 0); wrapping depends on the width only
    for k in (1, 2, 3):
        styled = bubbles._styled(fs * k, bold=bt == "shout", text=text)
        size = float(styled.chain.size)
        ew = int(bw_px * k)
        _, extents = bubbles._text_layout(text, ew, 0, pad * k, styled, size, False, em=em)
        layouts.append((k, ew, extents))

    def fits(h: float) -> bool:
        return all(bubbles._extents_fit_shape(
            [(x0, x1, y0 + int(h * k) / 2, y1 + int(h * k) / 2) for x0, x1, y0, y1 in extents],
            bt, ew, int(h * k), max(1, round(2 * k))) for k, ew, extents in layouts)

    bh = (len(layouts[0][2]) * fs * 1.4 + 2 * pad) * headroom
    if bw_px <= 2 * pad:
        return min(bh, cap)         # no height makes it fit
    step = max(4.0, (cap - bh) / 100)
    while bh < cap and not fits(bh):
        bh += step
    return min(bh + 1, cap)


def _resolve_template(ref: dict, warnings: List[str]) -> Tuple[List[dict], int, int]:
    kind = ref.get("kind", "builtin")
    if kind == "builtin":
        from .composer_builtins import get_template
        t = get_template(ref.get("id", ""))
        if not t:
            raise ValueError(f"builtin template not found: {ref.get('id')}")
        return [dict(e) for e in t["elements"]], t["width"], t["height"]
    if kind == "user":
        from .api.composer_templates import _load
        t = next((x for x in _load() if x.get("id") == ref.get("id")), None)
        if not t:
            raise ValueError(f"user template not found: {ref.get('id')}")
        return [dict(e) for e in t["elements"]], t.get("width", 600), t.get("height", 900)
    if kind == "rows":
        from .composer_builtins import gen_rows
        els = gen_rows(ref.get("rows", [1]), ref.get("margin", 2), ref.get("gap", 2))
        return els, 600, 900
    if kind == "custom":
        return [dict(e) for e in ref.get("elements", [])], \
            ref.get("width", 600), ref.get("height", 900)
    raise ValueError(f"unknown template kind: {kind}")
