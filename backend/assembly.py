"""Page assembly for the agent pipeline: template → page, slot filling,
auto dialogue bubbles. Deterministic, no LLM calls (the agent writes the
story; this module only lays it out)."""
import re
import uuid
from typing import List, Optional, Tuple

from .prose_dialogue import quoted_speech, sentences
from .render import bubbles

ROW_BUCKET = 5.0    # % of page height; slots whose y falls in the same
                    # bucket are treated as one row for reading order

# "Name：台词" names the speaker when Name matches a panel character
# (prevents ordinary colons like "时间：下午" from being misread).
SPEAKER_RE = re.compile("^\s*([^:：\n]{1,24}?)\s*[:：]\s*(.+)$")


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
    last. Ellipsis runs (……/...) only break at the END of the run."""
    characters = list(characters or [])
    out = _dialogue_parts(text, characters, max_bubbles)
    return [split_speaker(t, characters) if group is None else (who, t)
            for who, t, group in out]


def split_dialogue(text: str, max_bubbles: int = 3) -> List[str]:
    """The bubble texts of a panel's dialogue, ``Name: `` prefixes kept (see
    parse_dialogue)."""
    return [t for _, t, _ in _dialogue_parts(text, [], max_bubbles)]


def _dialogue_parts(text, characters, max_bubbles):
    """``(speaker, text, quotation number or None for a plain line)``."""
    if not text or not text.strip():
        return []
    out: List[tuple] = []
    quotation = 0
    for seg in (s.strip() for s in re.split(r"[\n]+", text) if s.strip()):
        quoted = quoted_speech(seg, characters)
        if quoted is not None:
            for who, speech in quoted:
                quotation += 1
                out.extend((who, s, quotation) for s in sentences(speech))
            continue
        out.extend((None, p, None)
                   for p in re.split(r"(?<=[。！？!?])(?!…)|(?<=…)(?!…)", seg) if p.strip())
    while len(out) > max_bubbles:
        i = next((i for i in range(len(out) - 1, 0, -1)
                  if out[i][2] is not None and out[i][2] == out[i - 1][2]), None)
        if i is None:
            break
        out[i - 1:i + 1] = [(out[i][0], f"{out[i - 1][1]} {out[i][1]}", out[i][2])]
    if len(out) > max_bubbles:
        tail = out[max_bubbles - 1:]
        who, merged, group = tail[0]
        for w, t, g in tail[1:]:
            merged += t if group is None and g is None else " " + t
            who = who if who == w else None
            group = g if group is None else group
        out = out[:max_bubbles - 1] + [(who, merged, group)]
    return out


def classify_bubble(text: str) -> str:
    """Auto-assembled dialogue is ALWAYS a plain speech balloon. Shout stars,
    whisper dashes and narration boxes are deliberate stylistic accents —
    sprinkling them on every exclamation line devalues them; add them via an
    element PATCH on the few lines that truly carry the beat."""
    return "speech"


def build_page(spec: dict, project: dict) -> Tuple[dict, List[str]]:
    """spec: {template, name, panel_ids, reading, bubbles, dynamic}.
    Returns (page, warnings); does not persist."""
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
        z = max((e.get("zIndex", 0) for e in page["elements"]), default=0) + 1
        for slot, pid in zip(slots, panel_ids):
            panel = panels.get(pid)
            if not panel:
                continue
            parsed = parse_dialogue(panel.get("dialogue") or "",
                                    panel.get("characters") or [])
            speakers = list(dict.fromkeys(sp for sp, _ in parsed if sp))
            opts = spec.get("bubbles") or {}
            els = [_make_bubble(clean, slot, page, opts, shot=panel.get("shot"))
                   for _, clean in parsed]
            _place_bubbles(els, slot, page, opts, reading)
            for (speaker, _), el in zip(parsed, els):
                if el:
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
                    z += 1
                    page["elements"].append(el)
    return page, warnings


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
                 shot: str = None, width: float = None) -> dict:
    """One balloon sized for its text; build_page moves it into place with
    _place_bubbles. ``width`` (% of the page) widens horizontal text."""
    fs = opts.get("fontSize", 14)
    pad = 10
    fw, fh = slot["width"], slot["height"]
    vertical = bool(opts.get("vertical", True))
    bt = classify_bubble(text)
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
    # shout/narration keys stay for bubbles those types via PATCH later —
    # assembly itself now only ever emits speech.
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
    return {"id": uuid.uuid4().hex, "type": "bubble",
            "bubbleType": bt, "text": text,
            "direction": "vertical" if vertical else "horizontal",
            "fontSize": fs, "backgroundColor": "#ffffff", "borderColor": "#000000",
            "tailPosition": "top",
            "x": slot["x"], "y": slot["y"],
            "width": round(bw, 2), "height": round(bh, 2),
            "rotation": 0, "locked": False, "visible": True}


PANEL_MARGIN = 0.05     # balloons keep this fraction of the panel clear on every side
BUBBLE_GAP = 2.0        # % of the page between balloons of one panel
TAIL = 0.15             # height of a balloon's tail, of its shorter side (draw_bubble: 0.12 * 1.2)
MIN_SQUEEZE = 0.5       # least height a balloon may keep: the renderer shrinks its font to
                        # fit, but below that it would start cutting text off


def _place_bubbles(els: List[dict], slot: dict, page: dict, opts: dict, reading: str) -> None:
    """Place one panel's balloons (in place) inside the panel, without
    overlaps: stacked in a zigzag if they fit, else side by side in rows, else
    (horizontal text) widened; what is still too tall is squeezed, down to
    MIN_SQUEEZE. Only dialogue that doesn't fit even then leaves the panel,
    at the bottom: a spilled balloon is better than lost words."""
    if not els:
        return
    ix, iy = slot["width"] * PANEL_MARGIN, slot["height"] * PANEL_MARGIN
    left, right = max(1.0, slot["x"] + ix), min(99.0, slot["x"] + slot["width"] - ix)
    top, bottom = max(1.0, slot["y"] + iy), min(99.0, slot["y"] + slot["height"] - iy)
    room_w, room_h = right - left, bottom - top
    if room_w <= 0 or room_h <= 0:
        return

    def needs(rows, gap):
        # the last row's tails hang below it: they may use the bottom margin
        tail = max(TAIL * min(el["width"] / 100 * page["width"], el["height"] / 100 * page["height"])
                   for el in rows[-1]) / page["height"] * 100
        return _rows_height(rows, gap) + max(0.0, tail - iy)

    for el in els:
        el["width"] = round(min(el["width"], room_w), 2)
    rows, gap = [[el] for el in els], BUBBLE_GAP
    if needs(rows, gap) > room_h:
        rows = _shelves(els, room_w)
    if needs(rows, gap) > room_h and els[0]["direction"] == "horizontal":
        wide = [_make_bubble(el["text"], slot, page, opts, width=room_w) for el in els]
        if _rows_height([[el] for el in wide], gap) < _rows_height(rows, gap):
            for el, w in zip(els, wide):
                el["width"], el["height"] = min(w["width"], round(room_w, 2)), w["height"]
            rows = [[el] for el in els]
    if needs(rows, gap) > room_h:
        gap = min(gap, 0.5)
        heights = needs(rows, 0)        # balloons and tail shrink together
        ratio = max(MIN_SQUEEZE, (room_h - gap * (len(rows) - 1)) / heights) if heights else 1.0
        if ratio < 1:
            for el in els:
                el["height"] = round(el["height"] * ratio, 2)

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


def _rows_height(rows: List[List[dict]], gap: float) -> float:
    return sum(max(el["height"] for el in row) for row in rows) + gap * (len(rows) - 1)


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
    layouts = []        # (scale, width, extents around y = 0); wrapping depends on the width only
    for k in (1, 2, 3):
        styled = bubbles._styled(fs * k, bold=bt == "shout", text=text)
        size = float(styled.chain.size)
        ew = int(bw_px * k)
        _, extents = bubbles._text_layout(text, ew, 0, pad * k, styled, size, False)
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
