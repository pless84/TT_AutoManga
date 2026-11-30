"""Quoted speech in prose dialogue, for page assembly.

Storyboard LLMs sometimes write a panel's dialogue as prose: ``'Can I buy you
a replacement?' Hellen asks with a soft smile.``. Only the quoted speech
belongs in a balloon. :func:`quoted_speech` finds it, conservatively: a line
it does not recognise as prose (no quotes, ``Name: text``, a scare-quoted
word, CJK) is left to the caller as it is."""
import re
from typing import List, Optional, Tuple

from .render.bubbles import has_cjk

Span = Tuple[int, int, str]        # start, end (after the closing quote), text inside

MAX_LINE = 2000     # longer lines are not parsed (quote matching is quadratic)
_OPEN = "'‘\"“"
_SINGLE_CLOSE = "'’"
_DOUBLE_CLOSE = "\"”"
_QUOTES = "'‘’\"“”"
_SPEECH_END = ".,!?…—–-"           # what quoted speech ends with, inside the quotes
# leading apostrophes that are no opening quote: 'em, 'cause, the '90s
_ELISION = re.compile(r"['‘’](?:em|tis|twas|cause|cos|til|till|bout|round|n|\d0s)\b", re.I)

_VERBS = (
    "says|said|asks|asked|adds|added|admits|admitted|agrees|agreed|announces|announced|answers|answered|"
    "begs|begged|breathes|breathed|calls|called|chuckles|chuckled|confesses|confessed|confirms|confirmed|"
    "continues|continued|cries|cried|declares|declared|demands|demanded|exclaims|exclaimed|explains|explained|"
    "gasps|gasped|giggles|giggled|grins|grinned|groans|groaned|growls|growled|hisses|hissed|insists|insisted|"
    "interrupts|interrupted|jokes|joked|laughs|laughed|mumbles|mumbled|murmurs|murmured|mutters|muttered|"
    "offers|offered|pleads|pleaded|promises|promised|protests|protested|replies|replied|responds|responded|"
    "screams|screamed|shouts|shouted|sighs|sighed|smiles|smiled|snaps|snapped|sobs|sobbed|stammers|stammered|"
    "states|stated|suggests|suggested|teases|teased|tells|told|thinks|thought|warns|warned|whimpers|whimpered|"
    "whispers|whispered|wonders|wondered|yells|yelled")
_VERB = re.compile(rf"\b(?:{_VERBS})\b", re.I)
_PRONOUN = re.compile(r"\b(?:he|she|they|his|her|hers|him|their|them)\b", re.I)
_SUBJECT_PRONOUN = re.compile(r"\W*(?:he|she|they)\b", re.I)
_FIRST_SECOND = re.compile(r"\b(?:I|me|my|we|us|our|you|your)\b", re.I)
_LABEL = re.compile(r"\s*([^:：\n]{1,24}?)\s*[:：]\s*\S")


def is_labelled(line: str, characters: List[str]) -> bool:
    """``Name: text`` / ``CAPTION: text``, as opposed to ``Jack says: "…"``."""
    m = _LABEL.match(line)
    if not m:
        return False
    name = re.sub(r"\s*\([^)]*\)\s*$", "", m.group(1)).strip()
    if any(c and c.casefold() == name.casefold() for c in characters):
        return True
    words = name.split()
    return bool(words) and all(w[0].isupper() or w[0].isdigit() for w in words) \
        and not _VERB.search(name) and not any(q in name for q in "\"“”")


def _ends(line: str, j: int) -> bool:
    """A closing quote at j may be followed by this."""
    return j + 1 >= len(line) or line[j + 1].isspace() or line[j + 1] in ",.;:!?)]}…—–-" + _QUOTES


def _opens(line: str, i: int) -> bool:
    return (line[i] in _OPEN and i + 1 < len(line) and not line[i + 1].isspace()
            and (i == 0 or line[i - 1].isspace() or line[i - 1] in "([—–" + _OPEN)
            and not _ELISION.match(line, i))


def _close_single(line: str, i: int, nested: bool) -> Optional[int]:
    """The quote that closes the single quote at i. Apostrophes look the
    same, so only one after sentence punctuation counts; with ``nested``,
    quotes opened inside are closed first."""
    depth = 0
    for j in range(i + 1, len(line)):
        if line[j] not in _SINGLE_CLOSE + "‘":
            continue
        if nested and line[j] in "'‘" and _opens(line, j):
            depth += 1
        elif line[j] != "‘" and not line[j - 1].isspace() and _ends(line, j):
            if depth:
                depth -= 1
            elif line[j - 1] in _SPEECH_END + _QUOTES:
                return j
    return None


def _spans(line: str) -> List[Span]:
    """Every quotation of the line that reads as speech."""
    spans: List[Span] = []
    i = 0
    while i < len(line):
        if not _opens(line, i):
            i += 1
            continue
        if line[i] in "\"“":
            close = next((j for j in range(i + 1, len(line)) if line[j] in _DOUBLE_CLOSE), None)
        else:
            close = _close_single(line, i, True) or _close_single(line, i, False)
        if close is None:
            i += 1
            continue
        inner = line[i + 1:close].strip()
        core = inner.rstrip(_QUOTES)
        before = line[:i].rstrip()
        # 'the "big" one': no sentence punctuation, or grown into the sentence
        ended = core[-1:] and (core[-1] in _SPEECH_END or line[close + 1:close + 2] == ",")
        introduced = not before or before[-1] in ",:;.!?…—–-)" + _QUOTES \
            or re.search(rf"\b(?:{_VERBS})$", before, re.I)
        if ended and introduced and re.search(r"\w", core):
            spans.append((i, close + 1, inner))
        i = close + 1
    return spans


def _names(characters: List[str]) -> List[Tuple[str, str]]:
    """(regex, character) for full names and unambiguous first names."""
    out = [(re.escape(c), c) for c in characters]
    firsts = [c.split()[0].casefold() for c in characters]
    for c, first in zip(characters, firsts):
        if first != c.casefold() and firsts.count(first) == 1:
            out.append((re.escape(c.split()[0]), c))
    return out


def _subject(clause: str, names) -> Optional[str]:
    """The one character a clause says is speaking or acting."""
    found = {c for pat, c in names if re.match(rf"\W*{pat}(?:,\s|\s+(?!(?:and|or)\b)[a-z])", clause, re.I)
             or re.match(rf"\W*(?:{_VERBS})\s+{pat}\b(?!['’]s)(?!\s+and\b)", clause, re.I)}
    if not found:
        found = {c for pat, c in names if re.search(rf"\b{pat}\s+(?:\w+ly\s+)?(?:{_VERBS})\b", clause, re.I)}
    return found.pop() if len(found) == 1 else None


def _clauses(text: str) -> List[str]:
    return [c for c in re.split(r"(?<=[.!?])\s+", text.strip()) if re.search(r"\w", c)]


def _speakers(line: str, spans: List[Span], characters: List[str]) -> List[Optional[str]]:
    names = _names(characters)
    narration = " ".join(line[a:b] for a, b in _gaps(line, spans))
    mentioned = {c for pat, c in names if re.search(rf"\b{pat}\b", narration, re.I)}
    out: List[Optional[str]] = []
    for k, (start, end, _) in enumerate(spans):
        before = _clauses(line[spans[k - 1][1] if k else 0:start])
        after = _clauses(line[end:spans[k + 1][0] if k + 1 < len(spans) else len(line)])
        who = None
        lead = before[-1] if before else ""
        if lead.rstrip()[-1:] in (",", ":"):              # Jack says, "…"
            who = _subject(lead, names)
        elif after and not after[0].rstrip().endswith(":"):   # "…" Jack says.
            who = _subject(after[0], names)
        elif lead and not _SUBJECT_PRONOUN.match(lead):    # Jack smiles. "…"
            who = _subject(lead, names)
        out.append(who)
    # "…," Jack says. "…": one named person speaks the whole line
    named = {w for w in out if w}
    if len(named) == 1 and mentioned == named and not any(
            _SUBJECT_PRONOUN.match(c) for a, b in _gaps(line, spans) for c in _clauses(line[a:b])):
        out = [named.copy().pop()] * len(out)
    return out


def _gaps(line: str, spans: List[Span]) -> List[Tuple[int, int]]:
    edges = [0] + [e for s in spans for e in s[:2]] + [len(line)]
    return list(zip(edges[::2], edges[1::2]))


def quoted_speech(line: str, characters: List[str]) -> Optional[List[Tuple[Optional[str], str]]]:
    """``(speaker or None, text)`` for each piece of speech quoted in a prose
    line; None when the line is not prose (letter it as it is)."""
    characters = [c for c in characters or [] if isinstance(c, str) and c.strip()]
    if len(line) > MAX_LINE or not any(q in line for q in _OPEN) or has_cjk(line) or is_labelled(line, characters):
        return None
    spans = _spans(line)
    if not spans:
        return None
    narration = " ".join(line[a:b] for a, b in _gaps(line, spans))
    if re.search(r"\w", narration):
        # «"Enjoy immediately." We've failed.» is speech quoting something:
        # narration is third person, or a (stage direction)
        if _FIRST_SECOND.search(narration):
            return None
        mentions = any(re.search(rf"\b{pat}\b", narration, re.I) for pat, _ in _names(characters))
        if not (mentions or _PRONOUN.search(narration) or _VERB.search(narration)
                or not re.search(r"\w", re.sub(r"\([^()]*\)", "", narration))):
            return None
    out: List[Tuple[Optional[str], str]] = []
    for (_, _, text), who in zip(spans, _speakers(line, spans, characters)):
        if out and out[-1][1].endswith(",") and text[:1].islower() and who in (None, out[-1][0]):
            out[-1] = (out[-1][0], f"{out[-1][1]} {text}")   # 'I think,' she says, 'we can.'
        else:
            out.append((who, text))
    return [(who, re.sub(r",$", ".", text)) for who, text in out]


def sentences(text: str) -> List[str]:
    """Balloon-sized pieces of quoted speech: split after ! ? … when another
    sentence starts."""
    return [p.strip() for p in re.split(r"(?<=[!?…])\s+(?=[A-Z0-9À-Þ*¿¡])", text) if p.strip()]
