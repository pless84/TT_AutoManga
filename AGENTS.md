# AGENTS.md — Operating TT_AutoManga as an Agent

This file is written for AI agents (Claude Code, ZCode, GPT-class tools, or
plain scripts) that drive TT_AutoManga over HTTP. Humans use the React UI;
you use the API. Both read and write the same project JSON, so anything you
build can be fine-tuned by hand afterwards — and vice versa.

## 1. What this is

TT_AutoManga turns a story into finished comic pages:

```
idea → panels (storyboard) → prompts → images (SwarmUI) → pages (layout +
bubbles) → preview PNG → PDF / ZIP export
```

FastAPI backend on `http://127.0.0.1:5180` (serves the UI too). Everything
lives under `data/`: `projects/<id>/project.json` is the single source of
truth, `assets/` holds image files, `exports/` holds generated PDF/ZIP.

```
Agent ──HTTP──> /api/agent/* ─┐
Human ──UI────> /api/*      ──┴──> project.json (panels + composerPages)
                                    ↕ images: /api/assets/file/<id>
                              LLM (OpenAI-compatible) + SwarmUI
```

Start the server: `python -m backend.main 5180` (probe: `GET /api/health`).
CLI alternative: `python -m backend.agent_cli <cmd>` (set `AUTOMANGA_URL` to
override the base URL).
MCP alternative: `python -m backend.mcp_server` exposes the same API as 31
typed MCP tools (any MCP client; `render_page_preview` returns image
content). A portable workflow skill lives at `skills/manga-maker/SKILL.md`
(agentskills.io format).
Code: `/api/agent/*` lives in the `backend/api/agent/` package
(`projects.py`, `generate.py`, `pages.py`, `output.py`, helpers in
`_common.py`); image generation itself is `backend/services/generation.py`.

### Access (login gate)

`/api/*` is behind one password and/or "Sign in with Google"
(`backend/core/auth.py`, `backend/api/auth_google.py`, middleware
`auth_gate` in `backend/main.py`). **Local callers are exempt**: a request
whose TCP peer is `127.0.0.1`/`::1`, whose `Host` is `localhost`, `127.0.0.1`
or `[::1]` (any port) and that carries no `X-Forwarded-For`, `Forwarded` or
`X-Real-IP` header never needs a session. That covers the
MCP tools, `agent_cli`, and the Comics converter (`automanga.js`, spawned by
`/api/comics` with `AUTOMANGA_URL=http://127.0.0.1:<port>`). Keep calling
`http://127.0.0.1:5180` directly, and don't add forwarding headers.
Everyone else needs the `am_session` cookie, which is what browsers get through
the reverse proxy (Caddy on `settings.auth.trustedProxy`, default
`192.168.1.11`, which is never treated as local).

- Host allowlist (DNS rebinding guard): every request, SPA included, whose
  `Host` is not `localhost`/`127.0.0.1`/`[::1]`, one of this machine's own
  names or LAN addresses (detected at startup) or a name in
  `data/settings.json` → `auth.allowedHosts` (default `[]`) gets 400. Before
  exposing a public name through Caddy (which forwards the original Host),
  add it there, e.g. `"allowedHosts": ["manga.madebypless.dk"]`.
- A local reverse proxy (e.g. `vite` dev server on :5173 proxying `/api`):
  without `xfwd: true` it sends no `X-Forwarded-For`, so its requests count
  as local only because `changeOrigin` rewrites Host to `localhost:5180`.
  Anything else it relays (a LAN browser on a `vite --host` server) is then
  treated as local too: set `xfwd: true` on the proxy when it serves other
  machines.
- Set or change the password on the server:
  `.venv/bin/python -m backend.core.auth set-password`. Add `--stdin` to read
  it from the first line of stdin. `logout-all` signs every device out, and
  `status` shows what is configured (never a secret). The password lives in
  `data/auth.json` (chmod 600) as a scrypt hash, a 32-byte secret and a
  version. Changing the password or running `logout-all` bumps the version.
- Sign in with Google (OpenID Connect; setup: `docs/GOOGLE_LOGIN.md`):
  - The OAuth client id and secret live only in `data/auth.json`
    (`set-google`, `--stdin` reads "id\nsecret"; `clear-google`), never in
    settings.json, and no API returns them.
  - `settings.auth.publicUrl` (default `""` = off) is the https URL browsers
    use; the redirect URI is always `<publicUrl>/api/auth/google/callback`
    (never derived from Host). `set-public-url <url>` sets it and adds its
    host to `allowedHosts`.
  - `settings.auth.googleAllowedEmails` (exact, lowercased; `allow-email` /
    `deny-email`, or Settings → Access). Removing an address ends its
    sessions at once.
  - `settings.auth.passwordLogin` (default `true`). `false`: remote
    `POST /api/auth/login` gets 403 `password login is disabled`. Local
    callers and the CLI still work, so the owner can't be locked out.
  - The CLI settings commands edit `data/settings.json` on disk; restart the
    server afterwards (it holds settings in memory).
  - `GET /api/auth/google/start?next=/path` (public) 302s to Google with
    PKCE S256, state, nonce and `prompt=select_account`. On any Host other
    than publicUrl's it 302s to publicUrl's start first. state, nonce,
    verifier and next ride in a signed HttpOnly `am_oauth` cookie
    (Path `/api/auth/google`, 10 min), not server memory.
  - `GET /api/auth/google/callback` (public) checks state, exchanges the
    code (client_secret_post + code_verifier), checks the ID token's claims
    (iss, aud/azp, exp, nonce, email_verified, allowlist; no signature check,
    since the token comes straight from Google over TLS), then sets
    `am_session` with `email` and 302s to `next`. `next` must be a relative
    `/path` (not `//`, no `\`), else `/`. On failure it 302s to
    `/?login_error=denied|not_allowed|invalid|misconfigured|rate`. Failures
    count against the login rate limiter.
- Endpoints:
  - `GET /api/auth/status` returns `{configured, authenticated, local,
    passwordLogin, google, googleUrl, email}`. `passwordLogin`: the password
    form works for this caller. `google`: the Google button works on this
    page (client stored, publicUrl set, and this Host is publicUrl's).
    `googleUrl`: publicUrl, when Google is set up but this is another host
    (e.g. the LAN IP). `email`: the session's Google account, if any.
  - `GET /api/auth/google` (gated) returns `{configured, publicUrl,
    redirectUri, allowedEmails, passwordLogin, password}`.
  - `PUT /api/auth/google/allowed {emails: [...]}` (gated): 400 on an
    invalid address, 409 when emptying the list while password login is off.
  - `PUT /api/auth/password-login {enabled}` (gated): turning it off gets 409
    unless a Google client, publicUrl and at least one allowed email exist.
  - `POST /api/auth/login {password}` logs in. 5 failures within 15 min
    lock that IP out (429 with `Retry-After`) for 15 min, each further
    lockout doubling up to 1 h; a successful login resets the IP. No global
    cap. Each attempt is counted before the password check, so parallel
    bursts are limited too.
  - `POST /api/auth/logout` signs this device out.
  - `POST /api/auth/logout-all` and
    `POST /api/auth/password {current, new}` need a session or a local
    caller.
- Responses from the gate:
  - remote without a session: 401 `authentication required`;
  - remote while no password is set: 503;
  - a POST/PUT/PATCH/DELETE whose `Origin` host differs from `Host`: 403,
    local callers included (CSRF).
  - Always public: the SPA shell, `/assets` and `/api/health`. There is no
    `/docs`, `/redoc` or `/openapi.json`; the schema is
    `GET /api/openapi.json`, behind the gate.
- `AUTOMANGA_DATA_DIR=<dir>` relocates all of `data/` (settings, projects,
  assets, auth, the character library and templates, layouts, archive,
  exports, …) for a throwaway second instance. Backend code builds every
  data path from `core.config.DATA_DIR`; `tests/test_data_dir_paths.py`
  fails on a module that builds its own `data/` path.

## 2. Units & conventions (read before writing any geometry)

- All element coordinates (`x`, `y`, `width`, `height`) are **percentages of
  the page** (0–100). Default page is 600×900 px.
- `fontSize` and `frameBorderWidth` are **pixels at 1× page scale** (600×900).
  The renderer multiplies by the render scale itself; you never do.
- Elements render in **ascending `zIndex`** order; higher = on top.
- `corners` (optional) deforms a frame into a quadrilateral: four keys
  `tl/tr/br/bl`, each `{x, y}` in percent **of the element's own bounding
  box**. Rectangle default: `tl(0,0) tr(100,0) br(100,100) bl(0,100)`.
- Reading order defaults to **rtl** (manga): page assembly fills slots
  right-to-left, top-to-bottom. Pass `reading: "ltr"` for western order.
- Element types:
  - `image` — a framed panel image (clipped, default 1.5px black border);
  - `page-image` — a **free-floating breakout image**: not clipped to any
    slot, alpha-composited above everything (use for transparent-background
    characters, SFX, splashes). Default border 0. Supports the same corners /
    rotation / offset / scale as `image`.
  - `image-slot` — empty placeholder (renders nothing).
  - `text` — text block; `direction: "horizontal" | "vertical"`; optional
    `strokeWidth` (0-20) + `strokeColor` draw an outline (the SFX look).
  - `bubble` — dialogue balloon: 6 `bubbleType`s (speech/thought/shout/
  whisper/narration/inner-voice), `tailPosition` (`top`/`bottom`/`left`/
  `right`), `direction` h/v, fontSize, colors, optional `speaker` (set by
  assembly from "Name：台词" dialogue).
- **Tail quirk** (inherited from the UI for parity): `tailPosition: "top"`
  renders the tail triangle **below** the bubble pointing down; `"bottom"`
  renders it **above** pointing up. To point a tail at a character below the
  bubble, use `"top"`.
- **Optional bubble lettering fields** (absent = the behaviour above,
  unchanged):
  - `tailTip: {x, y}` — a pointed tail aimed at that point, in fractions of
    the bubble's own box (unrotated; may be <0 or >1, e.g. `{x: 0.3, y: 1.8}`
    = below the bubble, left of centre). Overrides `tailPosition`; thought
    bubbles get three circles; narration has no tail. Validated to -2..3
    (at most 2 box sizes beyond the box); pages saved through
    `/api/projects/save` or `PUT …/composer-pages` are clamped into that
    range, and the renderer clamps too.
    One geometry in `backend/render/tails.py` and
    `frontend/src/components/composer/tailGeometry.ts`, both checked against
    `backend/tests/fixtures/tail_cases.json`.
  - `textAlign: "left" | "center" | "right"` — narration aligns to the box's
    padded edge, other shapes to the edge of the centred text block.
  - `markup: "stars"` — `*word*` is set as emphasis (bold, sheared italic;
    horizontal text only). Opt-in: without it stars are drawn literally.
- **Glyph fallback**: the server renderer draws text run by run through a
  font chain (`fonts.get_font_chain`: the lettering font, then symbol fonts —
  Arial Unicode, Apple Symbols, Segoe UI Symbol, DejaVu — then the CJK/Latin
  system fallbacks), so ♪ or CJK the lettering font lacks no longer render
  as boxes. Needs `fonttools` (in requirements.txt). Curly quotes
  in Latin text (and a Latin word's apostrophe in CJK text) never use a CJK
  font's full-width glyph when another font in the chain has a narrow one.
- **Auto balloons** (`assembly._place_bubbles`): a panel's balloons and their
  tails stay inside its (rectangular) box and don't overlap each other:
  stacked, else side by side in reading direction, else widened (horizontal
  text), else squeezed as far as the renderer still fits the whole text (the
  smaller `fontSize` is stored). Dialogue that still doesn't fit spills over
  the panel's bottom edge (its top edge at the page bottom) and may then cover
  a neighbour: shorten it or use a bigger slot.
- **Balloons avoid faces** (`backend/faces.py`, `face_avoid.py`): with a face
  detector installed, auto balloons of newly built pages move (and reshape,
  or shrink a little) off the faces in their panel's picture, keeping reading
  order; `tailPosition` is `top` or `bottom` by which side of the main face
  they end on. `bubbles: {"avoidFaces": false}` turns it off for a page. The
  detector is an optional file, `data/models/face-detector/model.onnx` (a
  YOLOv8 face model exported by `scripts/export_face_detector.py`, e.g. from
  SwarmUI's `Models/yolov8/face_yolov8m.pt`; never downloaded), run with
  onnxruntime (requirements-inference.txt) on the CPU, ~0.3 s per new picture
  (cached per file; at most 60 s per request, later pictures are then not
  avoided). Without it, placement ignores faces. Faces it misses, and
  pictures stored as data URLs or in rotated slots, are not avoided.
- **Auto tails point at the speaker** (`backend/speakers.py`, `tail_aim.py`):
  with a face detector, a newly built page's balloons get a `tailTip` aimed at
  their speaker's face, stopping short of it (a balloon already touching it gets a stub) and never past another face or
  balloon. Who is who: a panel with one character and one (clearly largest)
  face needs no model. Otherwise `settings.api.visionModel` (default `""` =
  off; Settings → API "Vision Model") names a vision model on the configured
  LLM endpoint, which gets the panel picture with its faces numbered plus the
  characters' prompt blocks (so panel pictures go to that endpoint; ~2.5 s per
  panel with a local Qwen3-VL 8B, cached per picture in memory, at most 90 s
  per request, before the project lock; after a failed call none for 60 s).
  A balloon whose way to the face is blocked is joined (`tailTip` at its
  outline) to the same speaker's balloon right before or after it.
  A speaker who was looked for and isn't in the picture among others, or can't
  be pointed at clearly, gets no tail (`tailPosition: "left"`). In prose
  dialogue, "she says" / "he says" (a verb of speech, not an action such as
  "he nods") names the one character of the panel it fits (by a lone
  `1girl`/`1boy` or "a tall woman" at the start of every character's block),
  unless the narration before it or an earlier line may bring in somebody else. Balloons with
  no known speaker, and panels nobody was recognised in, keep the plain tails.
  `bubbles: {"aimTails": false}` turns it off for a page.
- **Auto balloons near the speaker** (`face_avoid.arrange` with `speakers`):
  where a balloon's speaker was recognised (as above), it is moved near their
  head, above rather than below it, not over or nearer to somebody else's, so
  that its tail has a way to the face. Never at the cost of hiding more of a
  face, of reading order or of the panel's bounds. Needs `avoidFaces` and
  `aimTails` (both on by default). Placements are worked out before the
  project lock and remembered (`assembly._balloons`), so a long build doesn't
  hold up other writers.
- **Long lines**: while a panel has fewer than 3 balloons, an auto balloon of
  more than 60 characters is split at the full stop that balances it best (not
  after an abbreviation, inside quotes or brackets, in CJK text, a caption or
  an unknown speaker's line).
- **Recognition answers** (faces found, who is who) are kept through restarts
  in `data/recognition.db` (`backend/answers.py`, SQLite), by a hash of the
  picture file, the model and what was asked; a changed picture, model or
  character block is looked at again. Deleting the file is always safe; one
  found damaged (each answer has a checksum) is deleted and started anew.
- **Auto emphasis**: an auto balloon whose starred words read as emphasis
  (`*so*`, `**so**`; not `2 * 3 * 4`) gets `markup: "stars"`.
- **Auto marks**: balloons lettered by page assembly carry `auto: true`
  (bubbles you add yourself don't), and built pages store their `reading`
  (`rtl`/`ltr`). Re-lettering (`POST …/pages/{page}/reletter`, §4 5c)
  replaces exactly the `auto` balloons; a balloon edited by hand in the
  Composer keeps its mark, so it is replaced too. Copy a balloon's text into
  a new bubble (or PATCH `auto: false`) to keep it through a re-letter.
- **Wrapping** of horizontal bubble text: lines break at spaces, and spaces at
  line edges are dropped; a word breaks between characters only when it is
  wider than the line. CJK text breaks between any two characters, as before
  (a Latin word inside CJK text stays whole). Explicit newlines are kept. One
  rule in `backend/render/bubbles.py` `_wrap_text` and
  `frontend/src/components/composer/pageRenderer.ts` `wrapText` (Showcase ZIP,
  Composer export fallback), both checked against
  `backend/tests/fixtures/wrap_cases.json`; the live Composer canvas wraps with
  CSS. Text elements never wrap (newlines only).

## 3. Data model (contract)

Project JSON = `{ id, name, createdAt, updatedAt, version,
panels: Panel[], composerPages: ComposerPage[], settings }`.

- `version` is a save counter the server bumps on every write (do not set
  it; it is overwritten).
- Concurrent writers are safe: every load-modify-save of one project
  (agent PATCH/PUT, batch generation applying a panel image, Composer
  autosave, `/api/projects/save`) holds that project's lock, and those
  handlers run in the threadpool, off the event loop. A storyboard LLM call
  loads the project only after the LLM answers, so edits made meanwhile are
  kept.

- **Panel** (storyboard cell): `{ id, order?, scene, characters: string[],
  dialogue: string, shot?: "wide|medium|close-up|extreme-close-up|splash",
  location?: "<name in project settings.locations>",
  prompt: { turbo?, tags?, negativePrompt?, seed?, removeBG? },
  image?: "<asset URL or data URL>" }`.
- **ComposerPage**: `{ id, name, templateId, width, height, order,
  reading?, elements: ComposerElement[] }` (`reading`: `rtl`|`ltr`, set on
  pages built since re-lettering exists). Pages don't record their panel
  ids: a panel is on a page when an `image` (or `page-image`) element's
  `src`/`originalSrc` is its picture.
- **ComposerElement**: base `{ id, type, x, y, width, height, rotation,
  zIndex, locked, visible, corners?, frameBorderWidth? }` plus type fields
  (`src` for images, `content/fontSize/...` for text, `bubbleType/text/...`
  for bubbles). Canonical TypeScript definitions:
  `frontend/src/types/index.ts`.

Images are stored as files (`data/assets/<id>.png`) and referenced by URL
`/api/assets/file/<asset_id>` wherever a project JSON carries an image
(`panel.image`, `element.src`, `element.originalSrc`). Legacy data URLs are
silently converted on save.

UI endpoints agents may meet (`backend/api/project.py`, `assets.py`):

- `GET /api/projects/` lists **summaries**, newest first: `{id, name,
  createdAt, updatedAt, contentRating ("sfw"|"mature"|"" = unset), comicScript,
  pageCount, panelCount, cover, settings}` (`settings` holds only
  `comicScript`/`contentRating` when set, for the Comics converter; `cover` = first image of the first page, the
  same value the legacy `GET /api/projects/covers` map gives). The full
  project is `GET /api/projects/load/{id}` (or `/api/agent/projects/{id}`).
- `PUT /api/projects/{id}/composer-pages` takes either `{pages, base}` (every
  page) or `{changed, order, base}` (the Composer autosave: only changed or
  added pages, plus every page id in the new order; a stored page missing
  from `order` is deleted). `base` (the `pagesBase` from the last load or
  save; `null` = force) must match the stored pages, else 409 `{detail,
  base}`; an `order` naming a page the server lacks is also a 409. Returns
  `{success, base, updatedAt}`.
- `GET /api/assets/file/{id}?w=128|256|512` and
  `/api/archive/images/{id}/serve?w=…` serve a WebP thumbnail (made once
  into `data/assets/thumbs/`, never upscaled, alpha kept; other widths 400).
  Use the full URL (no `w`) for anything you render or export.
- Caching: asset/archive images (`private`, they sit behind the login gate)
  and the hashed `/assets/*` bundle files (`public`) are `immutable`; `index.html` is `no-cache`. JSON/JS/CSS/HTML over 1 KB is
  gzipped when the client asks; images, PDF and ZIP never are.

Machine-readable schema of the endpoints: `GET http://127.0.0.1:5180/api/openapi.json`
(behind the login gate; local callers pass).

## 4. Golden path (copy & adapt)

```bash
BASE=http://127.0.0.1:5180

# 1. Create a project
PID=$(curl -s -X POST $BASE/api/agent/projects -H 'Content-Type: application/json' \
  -d '{"name":"My Comic"}' | python -c "import json,sys;print(json.load(sys.stdin)['project']['id'])")

# 2. Write the storyboard (you write it — scene/characters/dialogue per cell).
#    Optional per-panel fields:
#    - "shot": wide|medium|close-up|extreme-close-up|splash — camera framing;
#      injected into the image prompt AND used by assembly (close-ups get
#      slimmer balloons; splash panels go solo in plan-pages).
#    - Dialogue lines "Name：台词" (or "Name: ") mark the speaker when Name
#      is in that panel's characters — the bubble records `speaker`, and with
#      2+ speakers in one panel the tails point opposite ways (check preview).
#      When Name is another panel's character (or a project character
#      block), not this panel's, the line is an off-panel voice: the label is
#      dropped from the balloon and no `speaker` is recorded.
#    - "CAPTION: text" (also NARRATION:, NARRATOR:, 旁白：) is lettered as
#      one narration box (bubbleType "narration", no tail) without the label;
#      an empty caption is left out. Use it for scene changes (§10).
#    - "Phone: text" (also Message:, Text message:, SMS:, Email:,
#      Notification:, Chat:) is lettered as one message box: a narration box
#      in the Comics importer's screen-text colours (#dff1ff / #10233a,
#      left-aligned), without the label and without a speaker; a stage
#      direction such as "(screen reads: '…')" shows only the words.
#    - A note in a speaker label: "Name (thought):" is a thought bubble,
#      "(whisper)" a whisper balloon, "(V.O.)"/"(O.S.)"/"(off)"/... an
#      off-panel voice (no speaker), any other note is dropped; a label
#      that is a character's own name ("Maya (younger)") is not a note.
#      "SFX:" lines get no balloon (add SFX as text elements, step 5e).
#    - Write speech, not prose. If a line does mix quotes and third-person
#      narration ('Hi!' Yuki says softly.), assembly letters only the quoted
#      speech and sets `speaker` when the narration names the panel character
#      speaking (backend/prose_dialogue.py). "Name: " / "CAPTION: " lines,
#      CJK lines and lines it can't read as prose keep their text.
curl -s -X PUT $BASE/api/agent/projects/$PID/panels -H 'Content-Type: application/json' \
  -d '{"panels":[
    {"scene":"Rain-soaked street, girl running","characters":["Yuki"],
     "dialogue":"Yuki：Get away!","shot":"wide"},
    {"scene":"Her face, rain and tears","characters":["Yuki"],
     "dialogue":"I cannot go back...","shot":"close-up"}]}'

# 3a. Batch-generate panel art (SwarmUI must be running; steps/sampler come from
#     global settings — read/write them via GET/PUT /api/agent/settings, or the
#     UI Settings tab — unless the project sets its own steps/cfgScale, step 4).
#     Returns HTTP 202 {"job_id": "...", "total": N}.
#     Per job you may override: model, steps, cfg_scale, loras, prompt_format ("danbooru"|"prose"),
#     init_image (+init_creativity) for img2img, seed, width/height, and
#     inject_characters (auto style/character prompt injection, default on).
#     variants: 1-4 generates N seeds; apply_variant: i binds variant i to the
#     panel (default 0) — generate 4, look at them, PATCH panel.image if a
#     different one wins.
curl -s -X POST $BASE/api/agent/generate-batch -H 'Content-Type: application/json' \
  -d "{\"project_id\":\"$PID\",\"concurrency\":1,\"jobs\":[
     {\"panel_id\":\"panel_1\",\"prompt\":\"1girl, rain, street, running, cinematic lighting\"},
     {\"panel_id\":\"panel_2\",\"prompt\":\"1girl, close-up, determined eyes\",\"model\":\"qwen_image_2.1_int8_convrot\",\"prompt_format\":\"prose\"}]}"

# 3b. Poll the job until status=="done" (items carry per-image results/errors)
JOB_ID=<take "job_id" from the 202 response above>
curl -s $BASE/api/agent/jobs/$JOB_ID

# 3c. Or generate a transparent-background overlay (breakout character):
#     If SwarmUI's RemoveBackground is broken, the backend falls back to local
#     rembg / white-threshold matting and reports alpha_method per asset.
curl -s -X POST $BASE/api/agent/generate -H 'Content-Type: application/json' \
  -d "{\"project_id\":\"$PID\",\"panel_id\":\"panel_1\",\"kind\":\"overlay\",
       \"apply_to_panel\":false,\"remove_background\":true,
       \"prompt\":\"1girl, upper body, surprised expression, simple pose\"}"

# 3d. Discover installed models (name + architecture metadata):
curl -s $BASE/api/agent/models

# 3e. Tune generation defaults without the UI (takes effect on next /generate,
#     persists to data/settings.json):
curl -s -X PUT $BASE/api/agent/settings -H 'Content-Type: application/json' \
  -d '{"currentSteps":28,"currentWidth":832,"currentLoras":[{"name":"ink","weight":0.8}]}'

# 4. (Optional, recommended) Set a project style profile + character prompt
#    blocks. `style` is appended to EVERY panel prompt; a character block is
#    injected whenever a panel lists that character (project entries override
#    the global Characters library). Inspect with GET .../characters.
#    `locations` is the same mechanism for recurring places (a panel opts in
#    via its `location` field); `bible` is a free-text story bible (worldview,
#    recap, established locations/props) — persisted with the project for
#    cross-chapter continuity; read it back via GET .../projects/$PID.
#    `model` (optional; "" clears it) is the SwarmUI model this project is
#    drawn with whenever a generation request names none (the Wizard's
#    "Cinematic anime" style sets Stylized/waiIllustriousSDXL_v170).
#    `steps` (1-150) and `cfgScale` (0-30) likewise replace the global
#    currentSteps/currentCfgScale for requests that send no `steps` /
#    `cfg_scale` of their own; `0` clears either (the global value applies
#    again), anything outside the range is a 400. The Wizard's "Painted
#    graphic novel" style sets model ZImage/z_image_turbo_bf16.safetensors
#    with steps 9 and cfgScale 1 (a turbo model burns at 28 steps / CFG 7);
#    styles without them, and "Use my default model", clear them.
curl -s -X PUT $BASE/api/agent/projects/$PID/settings -H 'Content-Type: application/json' \
  -d '{"style":"chinese ink painting style, muted colors",
       "characters":[{"name":"Yuki","prompt_block":"1girl, white hair, blue eyes, blue kimono"}],
       "locations":[{"name":"rain bridge","prompt_block":"old wooden bridge, heavy rain, lanterns"}],
       "bible":"ch1: Yuki loses the jade pendant on the rain bridge"}'

# 5. Assemble pages: template + slot filling + auto dialogue bubbles
#    (builtin ids: blank, manga-2v/2h/3/4/6/8, grid-12/21/23/32/232/323/223,
#     hero-br-4, hero-br-wide, hero-splash, photo-full, photo-grid-4, photo-grid-9;
#     webtoon long-strip: webtoon-3, webtoon-4-mix, webtoon-6 (800px column pages);
#     dynamic presets: dyn-2-slant, dyn-3-diag, dyn-hero-3, dyn-5-mix;
#     or {"kind":"rows","rows":[2,3]}, {"kind":"user","id":...}, {"kind":"custom",...})
#    "dynamic": true slants every non-hero frame (quadrilateral corners) for a
#     more cinematic page. List all templates + slot counts dynamically:
curl -s $BASE/api/agent/templates
curl -s -X POST $BASE/api/agent/projects/$PID/pages -H 'Content-Type: application/json' \
  -d '{"template":{"kind":"builtin","id":"manga-2v"},"panel_ids":["panel_1","panel_2"],
       "reading":"rtl","name":"ch1-p1","dynamic":true}'
# 5b. Heuristic pagination: chunk imaged panels into pages (splash panels go
#     solo), template picked by slot count; apply=true builds them all:
curl -s -X POST $BASE/api/agent/projects/$PID/plan-pages -H 'Content-Type: application/json' \
  -d '{"panels_per_page":4,"apply":true}'
# 5c. Pages are not append-only: delete a page, or set a new full order
#     (page_ids must be a permutation of all existing page ids):
curl -s -X DELETE $BASE/api/agent/projects/$PID/pages/<PAGE_ID>
curl -s -X PUT $BASE/api/agent/projects/$PID/pages/order -H 'Content-Type: application/json' \
  -d '{"page_ids":["<page2>","<page1>"]}'
#     Many at once, in one save (all or nothing; add = POST .../pages bodies,
#     appended in order; unknown remove ids are ignored) → {added: [{page,
#     warnings}], removed, page_ids} (page_ids = the new full order):
curl -s -X POST $BASE/api/agent/projects/$PID/pages/replace -H 'Content-Type: application/json' \
  -d '{"add":[{"template":{"kind":"builtin","id":"manga-4"},"panel_ids":["panel_1"]}],"remove":["<old page>"]}'
#     Re-letter a page in place after editing dialogue (the Storyboard's
#     "Rebuild this page"): frames, pictures, corners, text/SFX and
#     page-images stay; the `auto` balloons (on a page built before those
#     marks, every balloon centred in a frame that shows a panel) are replaced
#     by balloons placed as the builder places them, from each panel's
#     current dialogue. Frames are matched to panels by picture URL (origin
#     and `?w=` ignored); a frame showing no panel keeps its balloons. Reading
#     order: the page's `reading`, else inferred from frames sharing a row
#     (rtl when unsure) and stored. New balloons take the direction and
#     largest fontSize of the ones they replace (none: vertical only for
#     CJK dialogue). Body optional: {"bubbles": {"avoidFaces", "aimTails"}}
#     (both default true; anything else is a 400); 404 for an unknown page.
#     Faces/speakers are looked for before the project lock, like page builds.
#     → {page, warnings} (e.g. "panel panel_3: no dialogue"). MCP: reletter_page.
curl -s -X POST $BASE/api/agent/projects/$PID/pages/<PAGE_ID>/reletter
# 5d. Cover page: full-bleed art + outlined title, inserted as page 1.
#     Generate art first (POST /generate kind="cover"), or reuse a panel:
curl -s -X POST $BASE/api/agent/projects/$PID/cover -H 'Content-Type: application/json' \
  -d '{"title":"雨桥物语","subtitle":"第一卷","panel_id":"panel_1"}'
# 5e. SFX: styled text elements (fontSize + strokeWidth outline + rotation).
#     Preset onomatopoeia library:
curl -s $BASE/api/agent/sfx-presets

# 6. Fine-tune anything: add a floating overlay (transparent PNG above frames)
curl -s -X POST $BASE/api/agent/projects/$PID/pages/<PAGE_ID>/elements \
  -H 'Content-Type: application/json' \
  -d '{"type":"page-image","src":"<overlay asset url>","x":30,"y":10,"width":40,
       "height":30,"rotation":-8,
       "corners":{"tl":{"x":0,"y":10},"tr":{"x":100,"y":0},"br":{"x":100,"y":100},"bl":{"x":0,"y":90}}}'
#    ...or nudge a bubble / retype dialogue / deform a frame:
curl -s -X PATCH $BASE/api/agent/projects/$PID/pages/<PAGE_ID>/elements/<EL_ID> \
  -H 'Content-Type: application/json' -d '{"x":35,"rotation":5}'

# 7. LOOK at your page, then iterate (preview-render → adjust → re-render)
curl -s "$BASE/api/agent/projects/$PID/pages/<PAGE_ID>/preview.png?scale=2" -o page1.png
#    PNG by default (fast zlib level, every pixel). format=jpeg (&quality=1-100,
#    default 90) encodes ~100x faster at a quarter of the bytes: what the UI
#    shows. Renders are cached in memory (keyed on the page JSON, options and
#    the stamps of its image files and data/fonts) and carry an ETag (304 on If-None-Match); with
#    &v=<anything, e.g. updatedAt> the browser keeps it for a day. Decoded
#    images are shared between requests, so a re-render costs ~0.2 s.

# 8. Register locally-processed images as assets (e.g. your own matting/crop
#    output) without binding them to a panel:
curl -s -X POST $BASE/api/assets/file -F file=@dragon_alpha.png -F kind=overlay

# 9. Export the whole project
curl -s -X POST $BASE/api/agent/export -H 'Content-Type: application/json' \
  -d "{\"project_id\":\"$PID\",\"format\":\"both\",\"scale\":2,\"page_numbers\":true}"
# → {"pages": N, "pdf": {"path": "...", "url": "/api/export/download/..."},
#    "zip": {"path": "...", "url": "/api/export/download/..."}}
#    page_numbers stamps bottom-center numbers on every page but the first.
# (format "pdf" or "zip" returns only that key; download URLs are same-origin GETs)
# Once downloaded, delete AutoManga's copy (the file; exports made before
# 2026-11-28 also left a _pages/ folder, removed with the last file of its name):
curl -s -X DELETE $BASE/api/export/download/manga_1a2b3c4d_20261117_120000.pdf
```

**Export encoding** (every export: `/api/agent/export`, `/api/render/export`,
collection export; MCP `export_project`/`export_collection` take
`image_format`, `quality`, `dpi`):

- `imageFormat`: `"jpeg"` (default) or `"png"`. PDF page images are JPEG at
  `quality` (1-100, default 85), embedded as-is (DCTDecode). That is about a
  tenth of the size of `"png"` (lossless Flate), with no visible difference
  (46 dB luma PSNR on a real Comics page). An 87-page, 1650 px collection
  went from 1.65 GB to roughly 160 MB.
- `zipFormat`: `"png"` (default), `"webp"` (lossless, smaller) or `"jpeg"`.
  ZIP entries are `page_001.<ext>`, stored, written straight into the ZIP
  (no `_pages/` folder any more, no `pages_dir` in the response).
- PDF pages are `pdfWidthIn` inches wide (default 6.625, US comic trim), the
  height from the page's aspect ratio. They used to be 1 pt per page pixel
  (a 1650 px page was 23 inches wide).
- `dpi` (36-1200, optional): render every page at the scale that gives this
  many pixels per inch at `pdfWidthIn`, whatever its pixel width (600 px and
  1650 px pages come out the same size). Overrides `scale`.
- Files are written as hidden `.<name>.part` and renamed when complete.
  An invalid option is a 400.

Exports are pruned on every new export: `data/exports/` keeps nothing older
than 7 days and at most the 20 newest exports per project (grouped by the
name's `manga_<project id, first 8>` / `collection_<collection id, first 8>` /
`composer` prefix; other files there are left alone).

### Collections (episodes of a series)

A collection groups projects as the ordered episodes of a series
(`data/collections.json`; a project may be in several; deleting a project
removes it from every collection; ids of vanished projects are skipped with a
warning and reported under `missing`). Single-project export is unchanged.

```bash
curl -s $BASE/api/collections        # [{id, name, description, projectIds, cover, auto,
                                     #   episodes: [{id, name, pages, firstPageId, cover}],
                                     #   missing, pages, coverUrl}]
curl -s -X POST $BASE/api/collections -H 'Content-Type: application/json' \
  -d "{\"name\":\"Jade & Haile\",\"projectIds\":[\"$P1\",\"$P2\"]}"
# full new order (existing projects, no duplicates); cover = the page the
# generated collection cover uses ({projectId, pageId} or null)
curl -s -X PATCH $BASE/api/collections/$CID -H 'Content-Type: application/json' \
  -d "{\"name\":\"...\",\"description\":\"...\",\"projectIds\":[\"$P2\",\"$P1\"],
       \"cover\":{\"projectId\":\"$P1\",\"pageId\":\"$PG\"}}"
curl -s -X DELETE $BASE/api/collections/$CID        # projects untouched
# group "<Title> — <Subtitle>" names (also " - "), or identical names, >= 2
# per title, ordered by "Episode 3" / "Ep. 3" / "Part Two" / "Part II" in the
# subtitle, else by name. Creates/refreshes `auto: true` collections only; a
# collection you created or edited (auto false) is never touched.
curl -s -X POST $BASE/api/collections/auto-group
# → {created: [...], updated: [...], unchanged: [...], skipped: [...], collections}
```

**Collection export** (background job, one at a time → 409 while one runs):

```bash
curl -s -X POST $BASE/api/collections/$CID/export -H 'Content-Type: application/json' \
  -d '{"format":"both","scale":2,"pageNumbers":true,"episodeTitlePages":true,"cover":true}'
# → 202 {id, status:"running", done:0, total:N, warnings:[...]}
curl -s $BASE/api/collections/exports/$JOB
# → {status: running|done|error, done, total, error, warnings,
#    pdf: {url, name} | null, zip: {url, name} | null}
```

`cover` adds a generated page 1: the collection name over the largest picture
of the chosen cover page, else the first episode's first page (full-bleed,
without the page's balloons; the whole page when it has no picture). Generated
pages size their text by page width, so 1650 px Comics imports get titles as
large as 600 px pages do; `episodeTitlePages` (default on) puts a
generated page before each episode (collection name, the episode's subtitle,
a thumbnail of its first page); `pageNumbers` numbers every page
continuously across the collection, the cover excepted. Titles use font
family `title` when `data/fonts/` has one. Pages render one at a time, so
length does not matter. Files are `collection_<id8>_<timestamp>.pdf|.zip` in
`data/exports/`, pruned like other exports and deletable with
`DELETE /api/export/download/{name}`. Episodes whose project is missing or
has no pages are skipped (listed in `warnings`). MCP: `list_collections`,
`export_collection` (waits for the job).

**Preview-adjust loop**: render `preview.png` at every meaningful step and
actually inspect it (you can read images). Overlapping bubbles, clipped
faces, bad crops — fix them with element PATCH calls, then re-render.

## 5. Model & prompt format guide (read before generating)

Pick the prompt format per model — mismatched formats are the #1 quality killer
(western furniture in Chinese stories, literal-minded tag errors, etc.):

- **Danbooru-tag models** (SDXL family: `*Illustrious*`, `NoobAI`, …):
  comma-separated tags, quality tags at the end
  (`masterpiece, best quality`). Chinese content needs explicit anchor tags:
  `chinese dragon` (NOT plain `dragon` — you will get bat wings),
  `dragon throne`, `chinese architecture`, `tang dynasty`, `chinese clothes`,
  `paper lantern`, `ink (medium)`. Tags are literal: `deer antlers` may summon
  an entire deer — phrase carefully. Keep a **fixed descriptor block per
  character** repeated in every prompt for consistency.
- **Natural-language models** (`qwen_image*`, Z-Image `ZImage/z_image_turbo*`;
  the Wizard suggests prose for names matching qwen, flux, hidream, wan, sd3,
  kolors or z-image/z_image/zimage): write full Chinese/English
  prose. They understand culture natively (棋盘→围棋, 蟠龙宝座, 汉字可读) and
  render Chinese text. Rules: describe a **single illustration** — never write
  分镜/分格/comic page, or the model draws mini-panels inside one image;
  keep character descriptions as a consistent prose block per character.

`GET /api/agent/models` lists installed models with `architecture` metadata.
Per-request overrides (`model`, `steps`, `cfg_scale`, `loras`, `prompt_format`,
`init_image`, `init_creativity`) beat the project's `settings.model` /
`steps` / `cfgScale`, which beat global settings; batch jobs can mix models.
The steps and CFG actually used are recorded in the asset metadata
(`steps`, `cfg_scale`) and the PNG's parameters.
`prompt_format` also controls how auto-injection joins text (`, ` for tags,
`。` for prose) and is recorded in the asset metadata.

**Automatic injection** (on by default, `inject_characters: false` to disable):
project `settings.style` is appended to every panel prompt; for each character
named on the panel, its `prompt_block` (project → global Characters library)
is appended. Set them via `PUT /api/agent/projects/{id}/settings`.

**Prose looks**: a library character's `appearance` is a tag list, which SDXL
models want. It may also carry `appearanceProse`, the same look written as
sentences (Characters tab "Appearance (prose)", or `PATCH /api/characters/<id>
{"appearanceProse": "..."}`; text or null, else 422; stored trimmed, empty =
null). A `prompt_format: "prose"` generation (Z-Image, Qwen, the "Painted
graphic novel" style) injects it instead of `appearance`, falling back to
`appearance` when it is empty. The Wizard's look step starts a prose project's
characters from it too. A project's own `prompt_block` still wins over both.
The content rating reads it for minor terms, like `appearance`.

**Per-character LoRAs**: a character in the global library (`data/characters.json`,
`GET/PATCH /api/characters/{id}`) may carry `lora: {name, weight, trigger}` —
`name` is SwarmUI's LoRA name relative to `Models/Lora` without extension
(`SecondFloor/sf_nova`), `weight` defaults to 0.8, `trigger` (null = the file
name without `_`, `sf_nova` → `sfnova`) is the trained trigger word. PATCH
validates it (`null` or a name-less entry clears it); the Characters tab sets
it from a dropdown. For every panel character with a LoRA, generation adds its
trigger word to the prompt and its LoRA to the request — full weight on a
one-character panel, 0.6 × weight when the panel lists several — merged with
the request's/global `loras` by name (the panel character's weight wins). A
LoRA the prompt already tags (`<lora:SecondFloor/sf_nova:0.8>`, as converted
comic panels carry) is not added twice. Each one is recorded in `injected` as
`{"kind":"lora","text":"<lora:name:w>","name","weight","trigger"}`. It applies
to `/api/agent/generate` (with `inject_characters`) and to
`/api/assets/swarmui/generate` (from its `project_id`/`panel_id`).
`GET /api/assets/swarmui/loras` lists the installed LoRAs as
`{"loras":[{name, trigger, architecture}]}` (trigger from the model's
`trigger_phrase` metadata, else the name convention).

**Character-sheet references (IP-Adapter)**: a library character with a sheet
(`image`) and `refWeight` (0-1; missing/null/0 = off — an explicit opt-in,
PATCH rejects anything else with 422, 0 is stored as null) guides its **solo**
panels through SwarmUI's IP-Adapter: generation sends the sheet as
`promptimages` (`|`-joined data URLs) with `useipadapter` = the preset from
`settings.swarmui.ipadapterPreset` (default `PLUS (high strength)`; FaceID is
not used), `ipadapterweight` = refWeight, `ipadapterweighttype` =
`settings.swarmui.ipadapterWeightType` (default "prompt is more important") and
`ipadapterend` = `settings.swarmui.ipadapterEnd` (default 0.7). Those defaults
come from a seed-matched A/B on arthemyComics: "standard" over every step
burnt colours and pulled the pose toward the sheet; prompt-first weighting
released at 70% keeps the scene and inking and still carries face, hair and
outfit details (0.5 is a good refWeight). Panels listing several people
never get one (a single reference blends faces). A project entry
(`settings.characters[]`) may override `refWeight`/`image`; sheets are read
only from data URLs or `/api/assets/file/<id>`; the Characters tab uploads and
generates sheets into the asset store (`POST /api/assets/file`, kind
`character`) and keeps the URL, and `POST /api/characters/migrate-images`
moves remaining data-URL sheets out of `data/characters.json`
(→ `{migrated, failed}`, idempotent). Library and per-project character
images count as references for the startup orphan-asset cleanup. The
preset, weight type and end are in the Settings tab ("IP-Adapter"; weight
type one of `standard`, `prompt is more important`, `style transfer`).
`swarm_client.generate_image`
takes `prompt_images` / `ipadapter` / `ipadapter_weight` /
`ipadapter_weight_type` / `ipadapter_end` and sends nothing IP-Adapter unless both images and a
preset are given; `promptimages` is redacted in the payload log. Applied by
`/api/agent/generate` (recorded in `injected` as
`{"kind":"reference","name","weight","preset"}`, and as `ipadapter` in the PNG
metadata) and `/api/assets/swarmui/generate`.
`GET /api/assets/swarmui/features` → `{"ipadapter": bool, "presets": [...],
"preset": "<configured>"}` (a running backend with SwarmUI's `ipadapter`
feature; presets from `/API/ListT2IParams` `useipadapter`, cached 60 s); the
Characters tab's "Guide panels with sheet" slider is disabled when it is
false. SwarmUI downloads the IP-Adapter model and CLIP-Vision encoders
(~6.6 GB) on the first such generation; after that a referenced panel costs
about 12% more time than a plain one (62 s vs 55 s at 1024², 28 steps).

**Only what the model can use** (`backend/model_compat.py`): a LoRA, whether a
panel character's, the request's or the global one, is sent only to a model of
its family, and a sheet only to an SDXL or SD1.5 model (the families SwarmUI
has IP-Adapters for). Families come from SwarmUI's `architecture` metadata
(`ListModels`, looked up at most once a minute). So on Z-Image (the "Painted
graphic novel" style) the SDXL character LoRAs, their trigger words and the
sheets are left out. Each one left out is recorded in `injected` as
`{"kind": "lora-skipped" | "reference-skipped", "name", "reason"}`. Sent anyway
they did nothing: Z-Image ignores an SDXL LoRA, and for a sheet SwarmUI
fetched the SD1.5 IP-Adapter, a picture failing when that download failed.
When a model's or LoRA's architecture is unknown (SwarmUI unreachable, an
unclassified file), everything is sent as before. A `<lora:…>` tag written in
the prompt itself is SwarmUI's to read and is not checked. On such a model,
a character's likeness rests on its prompt block alone: write it as prose.

**Consistency & continuity tools**: fixed seeds make style-reproducible runs;
`init_image` (+`init_creativity` 0-1) runs img2img against an asset or data
URL — feed the previous panel (low creativity ~0.4-0.6) or a character sheet
in for continuity; `mask_image` (requires `init_image`) inpaints only the
masked region (mask semantics follow SwarmUI). `settings.locations` blocks
are injected for panels naming a location (`panel.location`), same mechanism
as character blocks.

**Print resolution / local upscale**: `GET /api/agent/inference-models` and
`POST /api/agent/upscale {asset_url, model, tile}` run a local ONNX x4
upscaler (Real-ESRGAN; models download on first use into data/models/).
Optional dependency: `pip install -r backend/requirements-inference.txt` —
without it the endpoint answers 503. Preview/export scale clamps at 8
(600x900 @8 = 4800x7200). Generated PNGs embed their full recipe as tEXt
chunks (`parameters` text block + `automanga` JSON) so any export stays
reproducible outside the asset index.

## 6. Image generation notes

- One generation path: `/api/agent/generate`, `/generate-batch` jobs and the
  Assets tab's `/api/assets/swarmui/generate` all run
  `backend/services/generation.py` `generate()` (conditioning, IP-Adapter,
  content rating, the SwarmUI call, alpha fallback, PNG recipe chunks, the
  asset store, binding to the panel). The Assets endpoint uses the global
  settings (or the project's own model/steps/cfgScale, when it sets them)
  and skips the style/location/shot/character prompt blocks (its
  prompt already has them); it answers `{success, image, asset_id, path,
  content_rating, notice?}`, `image` always an asset URL (also for an unknown
  project, which is then not bound), and `{success: false, error,
  content_rating}` with HTTP 200 when SwarmUI fails. A missing `panel_id` on
  `/api/agent/generate` with `apply_to_panel` is refused (400) before
  SwarmUI is called.
- SwarmUI must be reachable at the configured address (`GET
  /api/assets/swarmui/test` to probe). Steps/sampler/LoRA come from global
  settings (`data/settings.json` → `swarmui`); a project's `settings.model`,
  `steps` and `cfgScale` replace the global model/steps/CFG for it;
  model/steps/cfg_scale/loras may be overridden per request.
- `remove_background: true` asks SwarmUI to cut the background. If SwarmUI's
  remover is missing or broken, the backend falls back to local `rembg`
  (if installed) or white-threshold matting; each asset reports
  `alpha_method` (`swarmui|rembg|threshold`) and `has_alpha` — check them.
  For the threshold path, prompt for a plain white background.
- `variants: 1-4` generates N seeds (`seed, seed+1, ...`) per call; `seed: -1`
  or omitted = random.
- One SwarmUI generation call may take up to 15 minutes, time spent in
  SwarmUI's queue included (it draws one picture at a time, so pictures wait
  behind other clients' work); past that it fails with "no answer from
  SwarmUI within 15 min". `agent_cli` and the MCP tools wait 16 minutes.
- Generation is **idempotent and safe to re-run**; failed single calls return
  HTTP 502 with the SwarmUI error; batch items record their own error strings.
- `GET /api/agent/assets/{asset_id}` returns the generation-time metadata
  recorded for every asset (prompt, seed, model, alpha method) — your memory
  for reproducing or tweaking a panel after the fact.
  `POST /api/agent/assets/lookup {ids: [...]}` (≤ 5000) answers it for many
  at once: `{assets: {id: {asset, url, file_exists} | null}}`.
- The in-memory job table is lost on server restart — just re-submit.
- `POST /api/assets/file` registers arbitrary image bytes (e.g. your own
  post-processing output) as a reusable asset.

### Content rating (SFW default, opt-in Mature) and minor protections

Every generation path — `/api/agent/generate` and `/generate-batch` (so the
MCP `generate_image`/`generate_batch` tools and `agent_cli`), the Assets tab's
`/api/assets/swarmui/generate`, the Characters tab's sheet
`/api/characters/templates/generate-image` and the LoRA dataset generator —
runs through one function, `backend/content_rating.py` `apply_rating`, right
before SwarmUI is called.

- **The rating.** `data/settings.json` → `content.defaultRating`
  (`"sfw"` by default, or `"mature"`; Settings → Content rating, or
  `POST /api/settings/ {"content": {"defaultRating": "..."}}`) applies to
  generations without a project and to projects that set none. A project's
  own `settings.contentRating` (`"sfw"` | `"mature"`) wins:
  `PUT /api/agent/projects/$PID/settings {"contentRating": "mature"}` (`""`
  unsets it; anything else is 400), or the rating selector on its Showcase
  card. A character sheet uses the rating of the project it is generated for
  (the Characters tab sends none: the default). The LoRA dataset generator is
  **always SFW**.
- **Character ages.** Library characters have `age` (whole number 0-120, or
  `null` = unknown; Characters tab "Age", `PATCH /api/characters/<id>
  {"age": 34}`; 422 outside 0-120). A project entry in `settings.characters[]`
  may carry `age` too (it wins). A character is a **minor** if its age is
  under 18, or its name/appearance/description/prompt block reads as a minor
  ("N years old" / "N-year-old" / "aged N" / "N yo" with N < 18, or teen,
  teenage, kid, child, toddler, baby, schoolgirl, schoolboy, loli, shota,
  young girl/boy, little girl/boy, middle school, high school student,
  minor, ...; a minor description wins over an adult age). It is an
  **adult** if not a minor and its age is 18+, or its text says
  "N years old" with N >= 18 or "adult". Otherwise its age is **unknown**.
- **SFW** generations get `nsfw, nude, naked, nipples, cleavage, underwear,
  lingerie` added to the negative prompt (prompt otherwise unchanged).
- **Mature** generations drop those, and always get `adult, mature adult`
  in the prompt and `child, loli, shota, childlike, teen, young, underage,
  petite child body` in the negative — but only when every character on the
  panel (`panel.characters`, resolved like the LoRA/prompt-block injection)
  is a known adult and the panel's scene mentions no minor. A panel with a
  minor or a character of unknown age (or not in the library) is **forced to
  SFW**; the response carries `"notice": "forced SFW: Kim has no age ..."`
  and the `injected` list a `{"kind": "rating", "rating": "sfw",
  "requested": "mature", "forced": true, "notice": ...}` entry. Set the
  character's age to fix an unknown one.
- **Refusals.** In mature mode a prompt that mentions a minor (the terms
  above, "16 years old", "teenage", "schoolgirl", "underage", "preteen", ...)
  is refused with **HTTP 400** and a message naming the words — never
  silently rewritten. `/generate-batch` checks every job up front (400
  `job <i>: ...`).
- Every response and asset records the outcome: `content_rating` in the
  `/generate` response, the asset metadata (`GET /api/agent/assets/<id>`,
  with the `negative_prompt` actually sent) and the PNG's parameters.
- Showcase: mature projects show a "Mature" badge and blurred covers until
  clicked (once per browser session); the collection export dialog notes
  mature episodes (`/api/collections` episodes carry `contentRating`, the
  collection `mature`).
- Negative prompts reduce what a model draws; they do not guarantee it.
  Check mature output yourself.

## 7. Errors & limits

- FastAPI standard errors: `{"detail": "..."}`. 404 unknown project/page/
  element/job/asset; 400 validation (bad template, coordinates outside 0-100,
  duplicate panel ids, empty scene, unsafe id); 502 upstream LLM/SwarmUI
  failure. An unsafe project id is a 400 and a missing project a 404 on
  every endpoint. Any other unexpected error is a 500 `{"detail":
  "internal error"}`, never the exception text; the traceback is in the
  server log (`backend.main`, "unhandled error on <method> <path>").
- Panel ids are auto-filled as `panel_1..panel_n` when omitted; ids must be
  unique and `scene` non-empty.
- Project/folder ids become directory names on disk, so they must match
  `[A-Za-z0-9_-]{1,128}` — anything else is rejected with 400 (server-side
  generated ids always comply).
- Element `id`/`type` are immutable after creation (PATCH rejects them).
- Known approximations: italic styles render as regular on the server;
  assembled horizontal bubbles are as tall as the renderer's own wrapping
  needs (CJK: one em per character), at most 40% of the page, beyond which the
  font shrinks; vertical ones count one em per character (fine for CJK; pass
  `vertical: false` for Latin dialogue); one SwarmUI backend at a time.
- `GET /api/settings/` returns the LLM `api_key` masked (`****` + last 4);
  saving it back unchanged keeps the stored key (only a freshly typed value
  replaces it).
- The project JSON is plain and human-editable; the UI reads the same file.
  If you break geometry, worst case: fix by hand or rebuild the page.

## 8. CLI (same endpoints, less typing)

`python -m backend.agent_cli --help` — subcommands:
`health, projects, new, panels, set-panels, gen, batch, job, pages, element,
preview, export`. Each maps 1:1 to the API path documented above
(`preview` writes a PNG file; `gen`/`batch` talk to SwarmUI).

## 9. Optional: storyboard via backend LLM

If you don't want to write panels yourself, `POST /api/agent/storyboard`
`{project_id, text, detail_level 1-5, replace}` runs the configured
OpenAI-compatible LLM and stores the resulting panels. You lose creative
control over scene wording — most agents should write panels directly
(step 2 of the golden path) and skip this.

A writer's script (`PAGE 1` / `PANEL 1` / `VISUAL:` / `NAME (O.S.): line`, or
Markdown `## Page 1` / `**Panel 1.**`; the layout of
`docs/STORY_WRITER_PROMPT.md`) is not sent to the LLM: `backend/script_panels.py`
reads it one panel per script panel (both storyboard routes, the Storyboard tab
and the Wizard; the result carries `"source": "script"`, `detail_level` is
ignored). `scene` = the VISUAL without its camera word, which becomes `shot`;
`dialogue` = `Name: line` and `CAPTION: text` lines (tags such as (THOUGHT)
dropped, SFX left out, a line all in parentheses added to the scene);
`characters` = cast names written as names (`MAYA`, `Maya`) in the VISUAL plus
speakers who aren't off-panel ((O.S.), (V.O.), (on screen), (phone), …). An
off-panel speaker's line keeps its `Name:` label (page assembly drops it
from the balloon, see §4 step 2). Text without PANEL headings
goes to the LLM as before.

Every LLM call (`backend/core/openai_client.py` `chat_completion`) waits up to
15 min (`LLM_TIMEOUT`; a local model answers one request at a time, so a call
queued behind another, or a model still loading, takes minutes). Failures say
why: `timed out: no answer from <url> within 15 min ...` (`LLMTimeout`),
`could not reach <url>: ...`, `API Error <status>: ...`, and for an HTTP 200
without a chat reply (LM Studio sends `{"error": ...}` with 200 while a model
unloads) `the LLM answered with an error: ...` (`LLMBadReply`). The storyboard
asks once more after such a reply; its 502 detail is `LLM: <that message>`,
and each failure is logged ("storyboard failed").

### 9b. Comics scripts (the Comics tab, `/api/comics`)

`.comic` scripts live in the Comics repo (`$COMICS_DIR`, default
`~/Projects/Comics`, `scripts/<name>.comic`); a run calls its `automanga.js`,
which paints with comic.js and rebuilds the project here. Names are
`[A-Za-z0-9][A-Za-z0-9_-]*`.

- `GET/PUT /api/comics/scripts[/{name}]` list, read, save (`{text}`; 409
  while that script is being converted).
- `POST /api/comics/scripts/upload` (multipart: `files` up to 20, `overwrite`
  false by default; the Comics tab's upload button and drop on the script list)
  adds `.comic`/`.txt`/`.md` files to `scripts/`. The name comes from the file name
  (lower-cased, accents dropped, other characters `-`: "Rooftop Static.comic" →
  `rooftop-static`); UTF-8 only (a BOM is dropped), ≤ 1 MB each. A `.txt`/`.md`
  in the writer's layout (`TITLE:` / `PAGE 1 (6 Panels)` / `PANEL 1` /
  `VISUAL:` / `CAPTION (Jack):` / `JACK (O.S.):`, or Markdown `## Page 1`,
  `**Panel 1.**`; `comics.is_writer_script`) is converted first by the Comics
  repo's `convert.js --json` and the `.comic` saved, with `converted: true` and
  `warnings` (missing ages, unknown looks, panel counts; the script carries
  `// TODO` lines); a conversion error is `invalid`. Per file
  `{file, name, status: saved|replaced|exists|busy|invalid, error?, plan?,
  converted?, warnings?}`:
  an existing script is replaced only with `overwrite` (else `exists`, nothing
  written) and never while it is being converted (`busy`); a saved script is
  checked with `comic.js --plan` (`plan {ok, error, line}`) and kept even when
  it has a script error.
- `POST /api/comics/scripts/{name}/plan {text?, face?}` → `comic.js --plan`
  (`--stdin` when `text` is given, so unsaved text can be checked; the script
  need not exist then). Read-only, allowed during a run, 20 s timeout. Returns
  `{ok:true, panels:[{id, page, n, line, seedLine, seed, seedPinned, gen,
  model, face, prompt, negative, fix, painted, current, prev, mtime,
  variants:[{seed, same}]}]}` or, for a script error, `{ok:false, error,
  line}` (HTTP 200 either way). `current` = painted from this prompt/seed;
  `same` = the variant was painted from the current prompt, so pinning its
  seed reuses the picture.
- `POST /api/comics/runs {script, mode, face?, panels?, force?, variants?, uncut?}`,
  one run at a time (409), detached; poll `GET /api/comics/runs/current?since=N`,
  stop with `POST /api/comics/runs/current/stop`. Modes: `paint`,
  `no-paint`, `dry-run`, `repaint` (`--panels a,b [--force]`; without
  `force` only stale panels are painted and a variant pinned with
  `PANEL seed=` is copied in: the log says `from variant seed=`), `variants`
  (`--panels a,b --variants N`, N 2-8: paints seeds into `out/<name>/variants/`
  and imports nothing). `panels` are ids like `"1.2"`.
- `POST /api/comics/scripts/{name}/rewrite {text, start, end, action,
  instruction?, model?, remove_todo?}` (`backend/api/comics_rewrite.py`, the
  editor's "AI rewrite"): the configured LLM (`OpenAIClient.for_request`,
  stored endpoint/key, `model` overrides; temperature 0.7, max 4096 tokens,
  15 min timeout) rewrites `text[start:end]` (UTF-16 offsets, as a textarea
  gives them; unsaved text is fine, nothing is saved). `action`:
  `tighten_dialogue` | `enrich_description` | `draft_uncut` (only inside a
  `PAGE uncut`/`PANEL uncut` block; keeps `todo` unless `remove_todo`) |
  `custom` (needs `instruction`, ≤ 2000 chars). The model gets the header,
  the block and 40 lines around it. Minor protection: for `draft_uncut`, any
  uncut block and any block of a `rating: mature` script, the block's panels
  are planned as uncut panels (`comic.js --plan --stdin --uncut`) BEFORE the
  model is called; a minor, an unknown age or a plan error → 400 and nothing
  is sent. Returns `{suggestion, original, plan: {ok, error, line}, model,
  durationMs}`: `plan` checks the text with the block replaced (`--uncut`
  when the script has uncut blocks) plus the same minor check on the new
  block; a failing suggestion is still returned, flagged.
  `tighten_dialogue` and `enrich_description` must keep the block's
  PAGE/PANEL marker lines (count, order, arguments), else `plan.ok` is false
  with "the model changed the panel structure (expected N panels, got M)";
  and every line the action may not rewrite must come back unchanged and in
  order (blank lines ignored, whitespace normalised): `tighten_dialogue` may
  change only speech, `CAPTION` and `TEXT` lines, `enrich_description` only
  description prose, both `//` comments. Otherwise `plan.ok` is false with
  e.g. `the model removed "SFX (tr): KRZZT" (only dialogue may change)`.
  The prompt gives the header and context first, then the block between
  `<<<BLOCK>>>` and `<<<END>>>`, then the task; the answer is read between
  those markers when present and cut at any echoed prompt section
  (`<<<CONTEXT_AFTER>>>`, ...), trailing blank lines trimmed to the block's. LLM failures → 502
  with a hint (endpoint must end in `/v1`; model crashed in LM Studio).
  Concurrent calls are allowed.
- Batch AI rewrite (`backend/api/comics_rewrite_batch.py`, the Outline panel's
  "Batch AI…" and the "AI batch" view): `POST /api/comics/scripts/{name}/rewrite-batch
  {text, blocks: [{start, end, label, kind}], action, instruction?, model?, remove_todo?}`
  → 202 with the job. The client sends the block list (its outline of the same
  `text`: scenes, pages or panels, `kind` scene|page|panel|selection); blocks
  must be sorted, non-overlapping, non-empty and within the text (UTF-16
  offsets), ≤ 500, and `draft_uncut` needs every block uncut (400 otherwise).
  Each block is rewritten exactly like the single rewrite above, against the
  same snapshot `text`, one block and one LLM call at a time, in order, in a
  background thread; the minor pre-check runs per block and a refused block
  (`refused`) never reaches the model; a failing block doesn't stop the rest,
  but 3 blocks in a row that can't reach the LLM fail the job. One batch at a
  time on the server: 409 names the running one's script. `GET
  /api/comics/rewrite-batch/current?since=<seq>` → `{batch: {id, script,
  action, instruction, kind, model, status running|done|stopped|failed, error,
  total, done, failed, refused, snapshotHash, seq, startedAt, endedAt,
  results: [{index, label, kind, start, end, status
  pending|running|done|failed|refused, original, suggestion, plan {ok, error,
  line}, error, durationMs, seq}], partial}}` (with `since`, only results
  changed after that seq); `POST …/current/stop` (the block in flight goes
  back to pending); `DELETE …/current` clears a finished batch (409 while it
  runs). Nothing is written to the script: the UI applies accepted
  suggestions to its editor (bottom-up; when the text drifted from the
  snapshot, each block is found again by its `original`, near its offsets
  then anywhere unique, else skipped). `snapshotHash` is FNV-1a 32 over the
  text's UTF-16 units, `"<length>:<hex>"`. Restart-proof: the job (snapshot
  text included) is in `data/rewrite_batch.json`, written atomically on every
  change; at startup a running job's running block goes back to pending and
  the batch carries on.
- Images: `GET /api/comics/scripts/{name}/file/page_01.png` (or `draft_01`),
  `/panel/p01-02.png` (`p01-02.prev.png` = the one it replaced),
  `/variant/p01-02_seed4301.png`.

Content rating: a script's `rating: sfw|mature` header (default sfw; a
panel's `rating: sfw` keeps one panel SFW) and `age NAME: <n>` lines follow
the same rules as here (Comics README); `automanga.js` sets the project's
`contentRating` to the script's rating and fills a library character's `age`
from the script when it has none. A mature script's `--plan` panels carry
`rating` (and `notice` when forced SFW).

Uncut editions: a script's `PAGE uncut` / `PANEL uncut` blocks (Comics README,
"Uncut editions") make a second comic, built by `comic.js --uncut` into
`out/<name>-uncut/` and imported as its own project, "<Title> (Uncut) —
<Subtitle>", marked `comicScript: "<name>:uncut"` and rated `mature`. Runs and
`/plan` take `uncut: true` (→ `--uncut`; uncut panel ids `1.u1` / `u1.2` need
it), the page/panel/variant file routes take `?uncut=1` (uncut files
`p01-u01.png`, `u01-02.png`). `--plan --uncut` panels add `edition`, `stem`,
`regular` (copied from the regular edition), `rating`, `notice`, and the plan
lists `slots` (todo slots). The script listing adds `uncut`, `uncut_slots` and
`uncut_project_id`. Collections auto-group puts uncut editions in their own
collection "<Title> (Uncut)" (stored `mature: true`), never with the regular
episodes.

Pick a variant: `variants` run → set the seed in the script (`seed: N` line if
the panel has one, else `PANEL … seed=N`) → `PUT` the script → `repaint`
without force.

### 9c. LoRA training (Characters tab "Train LoRA", `/api/training`)

Character LoRAs are trained on a remote Linux GPU machine (ai-toolkit, the
sf_* SDXL recipe) over ssh/scp. No trainer is configured by default
(`training.host` and `baseModel` are `""`; starting a job then gets 400);
setup and troubleshooting: `docs/TRAINING.md`. Settings live in
`data/settings.json` → `training {host, os, toolkitDir, python, baseModel,
loraFolder, sampling, resolution, cacheTextEmbeddings}` (Settings tab "LoRA
training" or `POST /api/settings/ {"training": {...}}`, validated;
`GET /api/training/settings` shows them). `resolution` (default `[512, 768]`)
is the dataset bucket list: 1024 ran out of memory on an 8 GB RTX 3070 with
full-size panels.

- Datasets: `data/training/<slug>/img_NNN.png` + `img_NNN.txt` (the trigger
  word only) + `meta.json`. `GET/POST /api/training/datasets`
  (`{slug, trigger, characterId}`; `?character_id=` filters),
  `GET /api/training/datasets/{slug}`, `POST …/upload` (multipart `files`),
  `POST …/import {projectId, panelIds?}` (project panels),
  `DELETE …/image/img_003.png`, `POST …/generate {count, characterId?}`
  (background, LoRA-free, the character's appearance over a
  pose/angle/expression/shot grid, seeds 1000 + i·7919; status in the
  dataset's `generation`), `POST …/generate/stop`.
- Jobs: one at a time, ≥ 15 images. `POST /api/training/jobs {slug, name?,
  characterId?, steps (1500), resume?}` → poll `GET /api/training/jobs/current?since=N`
  (`phase` pushing → launching → running → finishing → done | failed |
  stopped, `step`/`steps` from the tqdm bar, `lines`/`next`/`partial` log,
  `events`) → `POST /api/training/jobs/current/stop`. On success the LoRA is
  at `~/SwarmUI/Models/Lora/<loraFolder>/<name>.safetensors`, SwarmUI's list
  is refreshed and the character gets `lora {name:"Comics/<name>", weight:0.8,
  trigger}`; in a script: `lora NAME: Comics/<name> 0.8 <trigger>`. An
  existing file is never overwritten: the pull goes to `<name>_2` (`_3`, …)
  and the character's lora uses that name (see the job's `lora`). A job
  whose collection failed (`failed`, `collectable: true`) is retried with
  `POST /api/training/jobs/current/collect`.
- Limits: 25 MB per image, 200 images per dataset (413 / 400); undecodable
  images or bad base64 → 400.
- Restart-proof: the job is in `data/training_job.json` and runs detached on
  the trainer; a restarted server resumes polling it. Interrupted while
  pushing → `failed`, start again; while launching, the job is adopted from
  the pid the launcher wrote to `<log>.pid` (or `failed` if it never
  started). Each job has its own remote dir
  `~/automanga-training/<name>/<job id>/`. A name whose `output/<name>` already has
  checkpoints is refused unless `resume: true` (ai-toolkit would continue it).

## 10. Making a comic a stranger can READ (craft rules)

Everything above moves pixels; it does not guarantee a readable comic. A
mechanically clean first production run still failed real readers on four
fronts: story jumps (scene cuts with no captions), bubbles covering faces,
bubble-style overload, and appearance drift (one hero, two beard colors; two
of him in one panel). The full playbook — reader test, storyboard grammar
(establishing shots, character intros, caption plan), the character
consistency protocol (rigid prompt blocks, one-instance-per-panel, extras
guarding, img2img chaining), lettering discipline (style budget, ≤14 char
bubbles, never cover a face, vertical-text quirks) and a 7-point visual QC
checklist with fix recipes — lives in `skills/manga-maker/SKILL.md` §0-§7.
Read it before authoring panels; its rules are stated as comic-craft
requirements, not API options. The two rules that pay off most:

- **Caption every scene change** (`bubbleType:"narration"`; a dialogue line
  `CAPTION: …` is lettered as one) — 「长安·卦摊」,
  「是夜·唐宫」. The reader does not know your script.
- **Prompt for negative space** where bubbles will go (「画面上方留白」) and
  keep bubble bodies off faces; a bubble may touch the speaker's head with
  its tail, never cover the face.
