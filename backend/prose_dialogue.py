"""Quoted speech in prose dialogue, for page assembly.

Storyboard LLMs sometimes write a panel's dialogue as prose: ``'Can I buy you
a replacement?' Hellen asks with a soft smile.``. Only the quoted speech
belongs in a balloon. :func:`quoted_speech` finds it, conservatively: a line
it does not recognise as prose (no quotes, ``Name: text``, a scare-quoted
word, CJK) is left to the caller as it is."""
import re
from typing import Dict, List, Optional, Tuple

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
# "Jack says, and Hellen replies", "Jack hears her say": whose words is unclear
_SECOND_ACTOR = re.compile(rf"\b(?:and|as|while|when|who)\s+(?!(?:\w+ly\s+)?(?:{_VERBS})\b).*\b(?:{_VERBS})\b"
                           r"|\b(?:hears|heard|listens|listened)\b", re.I)
_PRONOUN = re.compile(r"\b(?:he|she|they|his|her|hers|him|their|them)\b", re.I)
_CONTRACTION = re.compile(r"n['’]t\b|['’](?:re|ve|ll|m|d)\b|\b(?:he|she|it|that|there|what|who|let)['’]s\b", re.I)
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
    return not (_VERB.search(name) or "," in name or any(q in name for q in "\"“”"))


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
            elif line[:j].rstrip("*")[-1] in _SPEECH_END + _QUOTES:
                return j
    return None


def _spans(line: str) -> List[Span]:
    """The quotations of the line; [] unless every one is closed and reads
    as speech."""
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
            return []
        inner = line[i + 1:close].strip()
        core = inner.rstrip(_QUOTES + "*")       # *emphasis* may end the speech
        before = line[:i].rstrip()
        # 'the "big" one': no sentence punctuation, or grown into the sentence
        ended = core[-1:] and (core[-1] in _SPEECH_END or line[close + 1:close + 2] in tuple(",.!?"))
        introduced = not before or before[-1] in ",:;.!?…—–-)" + _QUOTES \
            or re.search(rf"\b(?:{_VERBS})$", before, re.I)
        if not (ended and introduced and re.search(r"\w", core)):
            return []
        # punctuation after the quote belongs to the speech: "great"!
        tail = "" if core[-1] in _SPEECH_END else line[close + 1]
        spans.append((i, close + 1 + len(tail), inner + tail))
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


def _subject(clause: str, names, speaking: bool = False) -> Optional[str]:
    """The one character a clause says is speaking or acting (``speaking``:
    with a verb of speech or expression)."""
    if _SECOND_ACTOR.search(clause):
        return None
    act = rf"\s+(?:\w+ly\s+)?(?:{_VERBS})\b" if speaking else r"(?:,\s|\s+(?!(?:and|or)\b)[a-z])"
    found = {c for pat, c in names if re.match(rf"\W*{pat}{act}", clause, re.I)
             or re.match(rf"\W*(?:{_VERBS})\s+{pat}\b(?!['’]s)(?!\s+and\b)", clause, re.I)}
    if not found:       # "Smiling, Jack says"
        for pat, c in names:
            m = re.search(rf"^(.*),\s+{pat}\s+(?:\w+ly\s+)?(?:{_VERBS})\b", clause, re.I)
            if m and not _VERB.search(m.group(1)) and not _PRONOUN.search(m.group(1)):
                found.add(c)
    return found.pop() if len(found) == 1 else None


def _clauses(text: str) -> List[str]:
    return [c for c in re.split(r"(?<=[.!?])\s+", text.strip()) if re.search(r"\w", c)]


# somebody else a later "she" or "he" may mean: "the nurse", mom, two women
_KIN = re.compile(r"\b(?:mom|mum|mommy|mummy|mama|mother|dad|daddy|papa|father|grand(?:ma|pa|mother|father)|granny|"
                  r"aunt(?:ie|y)?|uncle|sister|brother|sis|bro|ma['’]?am|sir|madam|miss|mister|doctor|nurse|officer)\b", re.I)
_SOMEBODY = re.compile(r"\b(?:the|an?|another|any\w+|every\w+|some\w*|one|two|three|four|five|several|many|both|his|her|"
                       r"their|my|your|our|this|that|these|those|who|"
                       r"(?:wo)?m[ae]n|girls?|boys?|lad(?:y|ies)|people|guys?|\w+(?:nurses|waiters?|guards?))\b", re.I)
# "smiles" may be a reaction to the quote before it; "says" can't
_EXPRESSION = re.compile(r"chuckl|giggl|grin|groan|gasp|laugh|sigh|smil|sob|breath|cr(?:y|ies|ied)|think|thought|wonder|"
                         r"snap|whimper|growl|hiss|tell|told|call|interrupt|beg", re.I)
_SAYS = re.compile(rf"\W*(she|he)\s+(?:\w+ly\s+)?({_VERBS})\b", re.I)
_SAYS_INVERTED = re.compile(rf"\W*({_VERBS})\s+(she|he)\b(?!['’])", re.I)


# the sentence before a quote does nothing but speak or smile: more ("She asks
# for help.") is usually what the quote answers
_BARE = re.compile(rf"\W*(?:(?:she|he)\s+(?:\w+ly\s+)?(?:{_VERBS})|(?:{_VERBS})\s+(?:she|he))"
                   r"(?:,?\s+\w+ly)?\s*[.…]?\s*$", re.I)
_ASKING = re.compile(r"\b(?:ask|offer|beg|demand|call|wonder|plead|interrupt|tell|told|tease|warn)", re.I)


def brings_somebody(text: str, characters: List[str]) -> bool:
    """The narration mentions people (or may: any noun with an article)
    besides these characters."""
    for pat, _ in _names(characters):
        text = re.sub(rf"\b{pat}\b", "X", text, flags=re.I)
    return bool(_SOMEBODY.search(text) or _KIN.search(text) or re.search(r"(?<=[^\s.!?…]\s)[A-ZÀ-Þ]\w+", text)
                or re.match(r"\s*(?!(?:He|She|They|X)\b)[A-ZÀ-Þ]\w*(?<!ing)\s", text))


def line_brings_somebody(line: str, characters: List[str]) -> bool:
    """brings_somebody for a line of dialogue: its narration, and whom the
    speech addresses (Mom?)."""
    spans = _spans(line) if len(line) <= MAX_LINE else []
    if _KIN.search(line):
        return True
    if spans:
        return any(brings_somebody(line[a:b], characters) for a, b in _gaps(line, spans))
    return not is_labelled(line, characters) and brings_somebody(line, characters)


def _pronoun_speaker(clause: str, said: str, alone: bool, pronouns: Dict[str, str]) -> Optional[str]:
    """Whom "she says" means; "she smiles" only after "…," or as the line's
    only sentence (``alone``)."""
    if _SECOND_ACTOR.search(clause):
        return None
    m = _SAYS.match(clause)
    who, verb = m.groups() if m else (None, None)
    if not m:
        m = _SAYS_INVERTED.match(clause)
        verb, who = m.groups() if m else (None, None)
    if not m or _EXPRESSION.match(verb) and not (alone or said.rstrip().endswith(",")):
        return None
    return pronouns.get(who.lower())


def _by_pronoun(line: str, spans: List[Span], characters: List[str], k: int,
                pronouns: Dict[str, str]) -> Optional[str]:
    start, end, said = spans[k]
    before = _clauses(line[spans[k - 1][1] if k else 0:start])
    after = _clauses(line[end:spans[k + 1][0] if k + 1 < len(spans) else len(line)])
    lead = before[-1] if before else ""
    if any(_KIN.search(t) for _, _, t in spans[:k + 1]) or any(
            brings_somebody(line[a:b], characters) for a, b in _gaps(line, spans)[:k]):
        return None
    if any(brings_somebody(c, characters) for c in before[:-1]):
        return None
    if lead.rstrip()[-1:] in (",", ":"):                # she says, "…"
        return _pronoun_speaker(lead, "", False, pronouns)
    if after and not after[0].rstrip().endswith(":"):   # "…" she says.
        if brings_somebody(lead, characters):
            return None
        return _pronoun_speaker(after[0], said, False, pronouns)
    if after or len(before) != 1 or not _BARE.match(lead):
        return None
    if k == 0:                                          # She smiles. "…"
        return None if _ASKING.search(lead) else _pronoun_speaker(lead, "", len(spans) == 1, pronouns)
    # "…," she says. "…": hers, unless it may be the answer
    if k + 1 < len(spans) or spans[k - 1][2].rstrip(_QUOTES + "*")[-1:] == "?" or _ASKING.search(lead):
        return None
    return _pronoun_speaker(lead, spans[k - 1][2], False, pronouns)


def _speakers(line: str, spans: List[Span], characters: List[str],
              pronouns: Dict[str, str]) -> List[Optional[str]]:
    names = _names(characters)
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
        elif lead:                                         # Jack smiles. "…"
            who = _subject(lead, names, speaking=True)
        out.append(who)
    # "…," Jack says. "…": nobody else acts, so Jack speaks the whole line
    # (but of "…" "…" with nothing in between, the two are usually two people)
    named = {w for w in out if w}
    if len(named) == 1 and all(re.search(r"\w", line[a:b]) for a, b in _gaps(line, spans)[1:-1]):
        clauses = [c for a, b in _gaps(line, spans) for c in _clauses(line[a:b])]
        if all({_subject(c, names)} == named for c in clauses):
            out = list(named) * len(out)
    if pronouns:
        out = [who or _by_pronoun(line, spans, characters, k, pronouns) for k, who in enumerate(out)]
    return out


def _gaps(line: str, spans: List[Span]) -> List[Tuple[int, int]]:
    edges = [0] + [e for s in spans for e in s[:2]] + [len(line)]
    return list(zip(edges[::2], edges[1::2]))


def _is_narration(gap: str, names) -> bool:
    """Every sentence outside the quotes reads as third-person narration or a
    (stage direction). Anything else may be speech: better to letter too much
    than to lose a line."""
    if any(re.search(rf"\b{pat}\s*:", gap, re.I) for pat, _ in names):
        return False        # "Hi!" Jack: "Yo!"
    for clause in _clauses(gap):
        if not re.search(r"\w", re.sub(r"\([^()]*\)", "", clause)):
            continue
        if re.search(r"[!?]", clause) or _FIRST_SECOND.search(clause) or _CONTRACTION.search(clause):
            return False
        if not (_PRONOUN.search(clause) or _VERB.search(clause)
                or any(re.search(rf"\b{pat}\b", clause, re.I) for pat, _ in names)):
            return False
    return True


def quoted_speech(line: str, characters: List[str],
                  pronouns: Optional[Dict[str, str]] = None) -> Optional[List[Tuple[Optional[str], str]]]:
    """``(speaker or None, text)`` for each piece of speech quoted in a prose
    line; None when the line is not prose (letter it as it is). ``pronouns``
    (``{"she": "Ann"}``) are those that fit one character of the panel."""
    characters = [c for c in characters or [] if isinstance(c, str) and c.strip()]
    if len(line) > MAX_LINE or not any(q in line for q in _OPEN) or has_cjk(line) or is_labelled(line, characters):
        return None
    spans = _spans(line)
    if not spans:
        return None
    names = _names(characters)
    if not all(_is_narration(line[a:b], names) for a, b in _gaps(line, spans)):
        return None
    out: List[Tuple[Optional[str], str]] = []
    for (_, _, text), who in zip(spans, _speakers(line, spans, characters, pronouns or {})):
        if out and out[-1][1].endswith(",") and text[:1].islower() and who in (None, out[-1][0]):
            out[-1] = (out[-1][0], f"{out[-1][1]} {text}")   # 'I think,' she says, 'we can.'
        else:
            out.append((who, text))
    return [(who, re.sub(r",$", ".", text)) for who, text in out]


def sentences(text: str) -> List[str]:
    """Balloon-sized pieces of quoted speech: split after ! ? … when another
    sentence starts."""
    return [p.strip() for p in re.split(r"(?:(?<=[!?…])|(?<=[!?…]\*))\s+(?=[A-Z0-9À-Þ*¿¡])", text) if p.strip()]
