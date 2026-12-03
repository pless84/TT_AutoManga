# Prompt for a story-writer AI

Paste the prompt below into the AI that writes your story, filling in the
bracketed parts. It asks for a script in the writer's layout, which the Comics
tab's upload converts to a `.comic` script (`convert.js` in the Comics repo).
After uploading, check the `warnings` and any `// TODO` lines (missing look,
age or gender), then run Plan before painting.

The Create wizard's Story step shows this prompt with a Copy button ("Prompt for
a writer AI"). It reads the ````text block below at build time
(`frontend/src/components/writerPrompt/storyWriterPrompt.ts`), so edit it here and
rebuild the frontend.

To use the AutoManga API directly instead, ask for JSON panels (`scene`,
`characters`, `dialogue` as `Name: line`, `shot`) as in AGENTS.md §4 step 2;
the rules below still apply.

````text
Write a comic script for [premise / genre / tone], [N] pages, in English.
The script will be drawn by an AI image model and lettered automatically,
so follow this format and these rules exactly.

FORMAT (plain text, nothing else):

TITLE: <Title>
ISSUE: 1
WRITER: <name>

CAST
- NAME (age): Woman|Man, hair colour and length, face, build, signature outfit.
  One line per character, exactly this shape: the name in capitals, the age
  as a number in brackets, a colon, then ONE comma-separated sentence that
  starts with "Woman" or "Man" (or Girl/Boy) and lists only visible looks.
  Example: - MARA (29): Woman, short red hair, freckles, slim build, green bomber jacket.

PAGE 1 (4 Panels)
PANEL 1
VISUAL: <camera word: wide / medium / close-up / extreme close-up / splash>,
<what is visible: who, where, doing what. One moment only.>
CAPTION: <place / time caption>
NAME: <spoken line>
NAME (O.S.): <line from someone off-panel>
NAME (WHISPER): / (SHOUT): / (THOUGHT): <line>
SFX: <sound word>

PANEL 2
...

RULES
1. Name each recurring place in ALL CAPS, plain A-Z letters only (no
   accents), right after a short description of it, the first time it
   appears: "Wide shot of a cramped coffee shop with brick walls, THE GRIND
   CAFE, at night." Use the same name every time after that.
   Only places and character names go in capitals.
2. Open every new location or time jump with a WIDE panel and a CAPTION
   naming it ("Harbor district — 2 a.m."). Never cut scenes without one.
3. Introduce each character in a medium or wide panel, ideally alone.
   At most one new character per panel.
4. One beat per panel, 3–5 panels per page. End each page on a hook.
5. At most 2 characters visible per panel (3 only in a wide panel).
   A narrow or close-up panel shows ONE person; other speakers are (O.S.).
6. VISUAL describes only what a camera sees: no thoughts, backstory or
   feelings the art can't show. Put the story in captions and dialogue.
7. Leave room for balloons: say where the empty space is ("sky above
   them", "dark wall on the left").
8. Never ask for written words in the art (signs, screens, letters).
   Put on-screen text as a quoted line in the VISUAL, e.g. phone reads "where are you?".
9. Dialogue is speech, not prose: no "she says softly". Keep balloons
   short (under ~15 words; split longer speeches over two panels).
10. Use at most 1–2 splash panels and at most one extreme close-up.
11. Describe each character's look the same way every time they appear.
````

## Why these rules

Checked against `convert.js` (Comics repo): a sample in this exact format
converts with no warnings or TODOs.

- Header fields go on separate lines: on one line, ISSUE and WRITER end up in
  the title.
- Cast lines: `NAME (age): Woman, looks…` → `character` + `age` lines with
  1girl/1boy. The gender word must open the looks sentence; a separate "A
  woman." sentence is dropped and the character gets a TODO.
- Places: the description is the noun phrase right before the ALL-CAPS name
  (camera words before it become the description otherwise); a non-ASCII
  letter (É) cuts the name.
- Other format: `NAME (age, traits)` introductions in a VISUAL also work; ALL-CAPS places →
  `place` lines; camera words → `shot:`; quoted on-screen words → `TEXT:`;
  `(O.S.)`/`(WHISPER)`/`(SHOUT)`/`(THOUGHT)` → balloon styles.
- Ages: a character without one has an unknown age (a `// TODO`, and mature
  panels with them are painted SFW).
- Rules 2–4: the reader test in `skills/manga-maker/SKILL.md`.
- Rules 5, 6, 8, 11: "What paints well" in the Comics README (narrow panels
  merge two people, the model can't write text, vague looks drift).
