# HANDOVER 2026-12-07: make the website feel human-made, calm and easy to use

Another agent implements this. It reads `AGENTS.md`, `CLAUDE.md`,
`docs/project/PROGRESS.md` and this file first.

## Context
The owner wants https://jashd12.github.io/forecast-arena/ to be friendlier, better looking and to read as made by a person with taste,
not as a generated template. I reviewed the live site on 2026-12-07 at 1280 px and 390 px (Playwright screenshots of the home, leaderboard,
questions, recruiters, value, guide and lab pages).

### What reads as "AI-built" today (concrete, from the screenshots and `src/arena/site/static/style.css`)
1. **The default SaaS look.** A dark navy hero with a purple radial glow, Tailwind-like indigo accent (`--accent: #3b3fc4`), a magenta
   second accent (`--bar-ai: #b4237f`), 14 px radius on every box, a soft shadow on every box, cards inside cards.
2. **Labels on everything.** An uppercase letter-spaced "kicker" above every heading ("LIVE BENCHMARK · AI VS CLASSICAL ML VS BASELINES",
   "WHO FORECASTS BEST?", "DEMO"), pill chips everywhere (`OFFICIAL`, `BACKTEST`, `AI`, `live`, `too early to tell`), and a "Built with" tag
   cloud of 13 technologies on the home page.
3. **Walls of the same component.** Every question card lists 16 forecasters with 16 bars (home page, 6 cards = about 100 bars); the
   spotlight lists 16 more. The page is 5,700 px tall on desktop and 12,500 px on a phone. Nothing is ranked or grouped.
4. **Jargon first.** "Brier score", "day-block bootstrap", "95% interval [-0.0655, -0.0414]", "paired difference" appear above the fold
   on the home and recruiter pages before any plain sentence says what happened.
5. **Everything is equally loud.** Same card style for the main result, a footnote and a tech list; bold run-ins in every paragraph;
   icon-in-rounded-square feature grids ("Why you can trust the numbers": three icon cards).
6. **Too many places to go.** 7 primary nav items plus 17 under "More"; the lab page is 62,000 px with 48 tables.
7. **Names that change.** The same forecaster is "AI agent with tools", `agent`, "agent (LangGraph)"; numbers are shown to 4 decimals.

### What is already good and must stay
No third-party requests, no cookies or storage, strict CSP, no JS needed for reading, both themes, WCAG AA contrast, 24 px tap targets,
link check, generated numbers (I5), "research project, not advice" wording (S12), baselines always visible (I7).

> **Update 2026-12-07 (owner):** the warm-paper and teal colour direction below was tried in stage 1 and rejected ("previous blue was good"). Keep the previous blue/indigo palette, navy header and hero (T533). Everything else in this handover (type, labels, nav, writing, page structure) still applies.

## Design direction: "a careful researcher's notebook", not a startup landing page
One idea carries the whole redesign: **a quiet, editorial page where the numbers are the decoration.** Think of a good data-journalism
piece (a newspaper's election tracker) or a well-kept personal research site: white or warm-paper background, one readable typeface,
strong typographic hierarchy, thin rules instead of boxes, charts drawn with intent, colour used only where it carries meaning.

### Visual system (replace the tokens in `style.css`; keep the variable names where tests or JS read them)
- **Colour.** Warm neutrals instead of blue-grey: paper `#fbfaf7`, ink `#1d1d1b`, muted `#6b6862`, rule `#e4e1da`. One accent, used for links
  and the current-page marker only: a deep teal or ink blue (for example `#1f5f8b`), not indigo/purple. Meaning colours stay but calmer and
  consistent: ML model, LLM family, baselines each get one hue (ML `#1f5f8b`, AI `#b5562c` terracotta, baseline `#8a877f` grey), checked
  for AA in both themes and for colour-blind separation (run the palette through a simulator, write the result in DECISIONS). Topic colours
  only on the small topic marker, never as backgrounds. Dark theme: warm charcoal `#161614`, not navy; no glow, no gradient anywhere.
- **Type.** One self-hosted variable font with personality for text and headings (for example Source Serif 4 for headings and the
  system sans for UI, or IBM Plex Sans; both OFL). Self-host the WOFF2 under `static/fonts/` with the licence file (no Google Fonts: the
  test `test_no_third_party_requests_scripts_only_self_hosted` forbids it, and LG München I made it a legal risk). Subset to Latin, under
  120 KB total, `font-display: swap`. Tabular figures (`font-variant-numeric: tabular-nums`) for every number. Sizes on a fixed scale
  (for example 14/16/19/24/32/44), line length 60 to 75 characters for prose.
- **Shape.** Radius 4 px or 0, shadows removed, boxes replaced by whitespace and 1 px rules. At most one boxed element per screen (the
  current result). No cards inside cards.
- **Labels.** Delete the uppercase kickers except on the home hero; replace chips with plain text ("official record", "backtest") in the
  muted colour; "too early to tell" becomes a sentence under the number, not a badge. Remove the "Built with" tag cloud from the home page
  (it lives on the stack page).
- **Icons.** Remove the icon-in-a-square feature grids. Where an icon helps (topic marker, external link), use a small inline glyph.
- **Numbers.** Two or three significant decimals on screen (0.167, not 0.1671); full precision in tables behind "details" and in the JSON API.

### Information architecture
- **Top nav: five items** — Today, Results, How it works, Try it, About me (the recruiter page). Everything else is reachable from a
  plain "All pages" sitemap linked in the footer, grouped (Results, Methods, Lab, Data, Project). No dropdown. Keep every URL (no page
  removed; the link check must pass).
- **One forecaster name everywhere** from `FORECASTER_NAMES` (`src/arena/site/content.py`), short and human: "ML model", "AI with data",
  "AI agent", "Base rate", "Yesterday's answer". Experimental variants are grouped under "Experimental AI agents (n)" and collapsed by default.

### Page by page (in priority order)
1. **Home (`templates/index.html`).** Order: one-sentence question in large type; one sentence of the current answer in plain words
   ("So far the ML model is ahead of the AI agents, but it is too early to tell"), generated from the standings; a single clean chart
   (the running race or the interval plot) drawn larger and annotated by hand-written labels next to the lines (no legend box); then
   "Tomorrow's questions" as a list, each row = question, the three headline forecasters as three numbers or a small dot strip, and the
   answer once known; "show all forecasters" expands. Spotlight card keeps the disagreement idea but shows the headline forecasters plus
   "6 experimental agents range from 27% to 84%". Then two short paragraphs ("How this works", "Why you can trust it") as prose with
   links, not icon cards. Target: under 2,500 px on desktop, under 5,000 px on a phone.
2. **Question card / question page (`questions_index.html`, `question.html`, macros `bars`/`bars_answered`).** A dot plot on one 0–100%
   axis (one dot per forecaster, headline three labelled, the rest as small grey dots) instead of 16 stacked bars; the outcome as a
   vertical line once known. Accessible: the same numbers in a table behind "details". Reuse the SVG helpers that draw the leaderboard
   forest plot (`site/` forest code, find it via `test_leaderboard_forest_and_about_architecture`).
3. **Results (`leaderboard.html`).** Lead with one sentence and the interval plot; the 25 tables become one main table plus per-topic
   tabs done with plain anchors (no JS) or `<details>`; columns reduced to name, score, interval, "vs base rate" in words.
4. **About me / recruiters (`recruiters.html`).** Written in first person, like a personal homepage: a short paragraph about the owner
   (from `site_content/recruiters.md`, owner-approved text only), then three projects-in-one-line with one plain number each, then the role
   cards as a simple two-column list without boxes. A photo slot only if the owner provides one (owner item). Keep the contact button.
5. **Try it (`value.html`, `play.html`, `ask.html`).** One landing page that introduces the three tools with a screenshot-sized
   preview each; inside each tool, controls aligned on a grid with labels above inputs, a primary button style that matches the new accent,
   chart styled like the rest (same font, rule colour, no default blue).
6. **Lab (`lab.html`).** A table of contents at the top (experiment name, one-line result, verdict word), each experiment collapsed in
   `<details>` by default; the five featured ones open. Target: first screen answers "what was tried and what came out".
7. **Charts everywhere.** One shared chart style: font, 1 px axis in the rule colour, no gridline clutter, direct labels, muted
   baseline grey, the accent only for the subject. Apply to SVGs generated in Python (standings, forest, race, profile cards) and in
   TypeScript (`site_ts/charging.ts`, `tsfm-demo.ts`).

### Writing (as important as the colours)
- Every page opens with one plain sentence that answers the page's question before any number.
- Remove filler and stacked qualifiers; prefer "The ML model is ahead so far" over "Supported: better than base_rate".
- Technical terms get one short gloss on first use, then a link to `methods.html`; no bold run-ins in every paragraph.
- Microcopy with a voice: empty states and footers written like a person ("No answers yet. The first ones arrive tomorrow at 09:30 UTC.").
- The agent must not invent facts about the owner; personal text comes from `site_content/` and is approved by the owner (HUMAN_TODO).

### Small human touches (cheap, effective)
- A hand-set footer line: "Built and maintained by Jashdeep Singh in <city>" (owner supplies the city) with the last build time.
- A real favicon drawn for the project (not a generic ring), and an OG image in the new style (`static/og.png`, regenerate by code).
- A "Changelog" page in plain prose generated from TASKS ticks, so the site shows it is cared for.
- Print stylesheet for the case study and question pages.

## Rules for the implementing agent
- Fresh `claude/` branch from `main`, one PR per stage below, never merge, never push `main`.
- Integrity rules unchanged: every number still comes from code (I5), baselines visible (I7), "research, not advice" visible (S12),
  live and backtest clearly labelled (I4) — in plain words instead of chips.
- No new runtime dependency, no CSS framework, no JS framework, no third-party request, no web-font CDN. The font is a vendored file
  with licence and sha256 (pattern: `third_party/sqljs.md`).
- Keep every URL and every element id that a test, `site_ts/*.ts` or `tools/a11y/*.js` relies on; update tests that pin old wording
  only where the wording intentionally changed, never weaken an assertion.
- Accessibility must not regress: `make a11y` (axe, layout at 1366/1024/390, 24 px targets, play and SQL checks) passes in both themes.

## Stages (one PR each)
1. **Tokens and type:** new palette, font, scale, radius, rules, dark theme; remove glow/gradients/shadows; screenshots before/after.
2. **Nav, footer, sitemap, names:** five-item nav, footer sitemap, one name per forecaster, number formatting helper.
3. **Home + question dot plot.**
4. **Results, recruiters ("About me"), Try-it landing.**
5. **Lab table of contents, chart style pass (Python SVGs and TS charts), changelog, print CSS, OG image, favicon.**
6. **Writing pass** over every template using the rules above; owner approves personal text.

## Verification (each stage)
- `make check`, `make site-e2e`, `make a11y`, the docker-style build without `evals/results` (lesson from PR 107/108), and a run with the
  `pytz`-less shim (lesson from PR 108).
- Screenshots at 1280 px and 390 px, light and dark, of home, results, a question page, recruiters, value and lab, committed under
  `docs/site-screenshots/<stage>/` and attached to the PR, before and after.
- Page height budgets (home under 2,500 px desktop and 5,000 px phone) checked by a small Playwright script added to `tools/a11y/`.
- A "taste checklist" in the PR body: no gradient, no glow, no uppercase kicker outside the hero, at most one boxed element per screen,
  one accent colour, tabular figures, every page opens with a plain sentence.

## Owner items (HUMAN_TODO)
- Approve the first-person text on the recruiter/about page and the footer line (city).
- Optional: a photo for the about page.
- Pick the font if the default (Source Serif 4 + system sans) is not wanted.
