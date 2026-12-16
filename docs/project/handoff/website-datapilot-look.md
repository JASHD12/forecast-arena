# HANDOVER 2026-12-16: restyle the Forecast Arena site in the DataPilot look (light, blue, professional)

Another agent implements this. Read `AGENTS.md`, `CLAUDE.md`, `docs/project/PROGRESS.md` and this file first.
Status: approved by the owner on 2026-12-16 and built as one task, T592 (the five tasks below were done together). Differences from the plan: the focus ring uses the accent colour (`#90a9ff` is only 2.2:1 on white), the hero glow was removed instead of whitened, and `og.png` is rendered by `tools/og/render.js`.

## Context

The owner wants https://jashd12.github.io/forecast-arena/ to change colours and look more professional, using
the DataPilot site (https://jash700-datapilot-api.hf.space/, source `JASHD12/datapilot` → `frontend/styles.css`) as the reference.

Reviewed on 2026-12-16 (screenshots of both sites at 1280 px, light and dark):

| | Forecast Arena today | DataPilot (reference) |
|---|---|---|
| Header | near-black bar (`--ink #10162a`), white pill for the current page | white surfaces, thin `#dfe5f0` rules |
| Hero | dark navy→purple gradient block with a glow, translucent cards | pale blue panel, navy headline, white cards |
| Accent | indigo `#3b3fc4` plus magenta `#b4237f` kickers/bars | one cobalt blue `#305ce8`, soft blue fills `#edf2ff` |
| Type | Source Serif 4 headings, system sans body | Plus Jakarta Sans headings (800, tight tracking), DM Sans body |
| Feel | heavy, dark, "landing page" | light, calm, product-like |

Owner's decisions (asked 2026-12-16):
1. **Keep the top navigation.** No sidebar. Restyle only.
2. **Hero becomes light**, with a few *different soft light tints* (not one flat blue), and must feel as professional as DataPilot.
3. **Fonts: Plus Jakarta Sans for headings, DM Sans for body**, self-hosted.

History to respect: a warm-paper/teal palette was tried on 2026-12-07 and rejected ("previous blue was good",
`docs/project/handoff/website-redesign.md`). Stay in the blue family. Do not reopen that handover's content/wording work.

## Scope

In: colours, fonts, and the look of shared components on every page (CSS-first). Out: page content, wording, numbers,
navigation structure, URLs, chart data, the series palette, the Hugging Face Space app, `profile_cards.py` (GitHub-themed on purpose).

## Design tokens (replace values in `src/arena/site/static/style.css` lines 5–43; keep every existing variable name)

Contrast ratios below were computed (WCAG formula) on 2026-12-16; `make a11y` remains the judge.

**Light**
| Token | New value | Note |
|---|---|---|
| `--bg` | `#f5f7fb` | page |
| `--surface` / `--surface-2` | `#ffffff` / `#f0f3f9` | cards / table heads, hovers |
| `--fg` | `#111e3a` | navy ink, 15.4:1 on bg |
| `--muted` | `#536582` | 5.5:1 on bg, 5.3:1 on `--surface-2` |
| `--line` | `#dfe5f0` | |
| `--accent` / `--accent-ink` / `--accent-soft` | `#2f55d4` / `#ffffff` / `#ecf1ff` | 6.2:1 on white |
| `--accent-strong` (new) | `#2143ad` | text on `--accent-soft` (7.5:1), hover of primary button |
| `--ink` / `--ink-fg` / `--ink-muted` | `#111e3a` / `#f3f6fc` / `#c3cde3` | only for blocks that stay dark (none planned in light theme) |
| `--bar` | `var(--accent)` | |
| `--bar-ai` | `#7455d9` | replaces magenta; check ≥3:1 against `--track` |
| `--track` | `#e6ebf5` | |
| `--shadow` | `0 1px 2px rgb(22 48 110 / 4%), 0 2px 6px rgb(22 48 110 / 4%)` | much lighter than today |
| `--radius` | `14px` (unchanged) | |
| New tints (bg / ink) | blue `#edf2ff`/`#2143ad`, violet `#f1edff`/`#5a3fc0`, mint `#e6f6f0`/`#0b6b57`, amber `#fff4df`/`#8a5a00` | name them `--tint-blue`, `--tint-blue-ink`, …; each pair ≥5.4:1 |

Unchanged: `--yes*`, `--no*`, `--banner*`, topic colours `--c-*`, and **all series colours `--s1`…`--s24`, `--sref`**
(validated by `scripts/colour_check.py`, pinned by `tests/unit/test_catalog.py` to three definition blocks).

**Dark** (SPEC requires both themes; there are two identical dark blocks — `@media (prefers-color-scheme: dark)` and
`:root[data-theme="dark"]` — update both): `--bg #0b1020`, `--surface #121a30`, `--surface-2 #18223d`, `--fg #e8edf8`,
`--muted #a3b0cb` (≥7.2:1 on all three), `--line #26324f`, `--accent #93abff` (7.8:1 on surface), `--accent-ink #0b1020`,
`--accent-soft #1a2650`, `--accent-strong #b7c7ff`, `--track #222c47`; dark tints blue `#16224a`, violet `#221c47`, mint `#0f2b2a`,
amber `#33270c` with light inks (`#b7c7ff`, `#cdbfff`, `#8fe0c8`, `#f2cf7a`) — verify each pair ≥4.5:1 before use.

## Fonts (self-hosted; the site makes no third-party request and the CSP is `default-src 'self'`)

- Follow the existing pattern exactly: `third_party/fonts.md`, `third_party/licenses/*-OFL.txt`, `tests/unit/test_site_font.py`.
- Vendor the Latin-subset variable-weight WOFF2 of **Plus Jakarta Sans** and **DM Sans** into `src/arena/site/static/fonts/`.
  Expected source: npm `@fontsource-variable/plus-jakarta-sans` and `@fontsource-variable/dm-sans`
  (`files/*-latin-wght-normal.woff2`) — **confirm on the registry first** (AGENTS 2.2b), record version, byte size, sha256 and
  the OFL licence in `third_party/fonts.md` and `docs/SOURCES.md`, one line in `docs/project/DECISIONS.md`.
- Remove `source-serif-4-latin-wght-normal.woff2`, its `@font-face` and its licence file; update `test_site_font.py` to pin both new
  files with the same assertions per file (sha256, size < 120 kB, OFL text present, `font-display: swap`, no `http` in `@font-face`).
- CSS: `--display: "Plus Jakarta Sans", <system sans stack>`; `--sans: "DM Sans", <system sans stack>`. Keep `--serif` as an alias of
  `--display` so no rule breaks, then replace its uses. Headings: weight 700–800, `letter-spacing: -.03em`, tighter line-height.
- Risks to check: (a) `tests/unit/test_site_pages.py:112` forbids `@import`, `url(http` and `fonts.g` in the CSS; (b) numbers must stay
  aligned in tables — if the subset lacks tabular figures, keep `td.num`, `.val`, `.big` on the system stack; (c) generated SVG charts size
  their labels for a font (see `style.css` ~line 904 and `src/arena/site/charts.py`) — confirm no label overlaps or clips after the switch
  (`tools/a11y/layout.js` plus screenshots); (d) page weight budget `tools/a11y/budgets.json` `max_kb: 600`.

## Component changes (all in `style.css` unless noted; ~225 hard-coded hex values and 22 `rgba(255…)`/`color-mix` uses need a pass)

1. **Header** (`.site-header`, lines 53–67, 618–621, 640–677, 718–768): white `--surface` bar with a 1 px `--line` bottom border, sticky as now.
   Brand in `--fg` (display font, 800). Nav links `--muted`; hover `--surface-2`; current page = `--accent-soft` background with
   `--accent-strong` text (DataPilot's active item). Theme toggle and "Rehearsal" pill: bordered `--line`, `--fg` text. Phone menu keeps
   its markup (`details.menu-m`) — restyle only.
2. **Brand mark and favicon**: inline SVG in `templates/base.html:31` and `static/favicon.svg` use `#9ea4ff`/`#f08bcf` on dark; redraw
   the same target rings in `#2f55d4` and `#7455d9` on a `--accent-soft` rounded square (DataPilot-style tile). `theme-color` meta
   (`base.html:8`): light `#ffffff`, dark `#0b1020` via two `media` metas.
3. **Home hero** (`.hero`, `.hero-home`, `.hero-facts`, `.standings`, `.stat`; lines 87–101, 318–455, 678–683): background
   `linear-gradient(120deg, var(--tint-blue) 0%, var(--tint-violet) 55%, var(--tint-mint) 100%)`, 1 px `--line` border, radius 18 px, no
   glow (`.hero-home::after` removed or made a faint white highlight). Headline `--fg`, body `--muted`, kicker `--accent-strong`.
   Fact tiles and the Standings/Backtest cards become solid `--surface` cards with `--line` border and `--shadow`; numbers `--fg`.
   Every `#fff`, `#c7cbff`, `rgba(255,255,255,…)` and `--ink-*` use inside the hero must be replaced by tokens, or text turns invisible.
   In dark theme the hero uses the dark tints with the same structure.
4. **Buttons** (`.btn`, lines 207–215): 10 px radius, 42 px min height, weight 650. Primary = `--accent` fill, hover `--accent-strong`;
   secondary = white with `#d2dbed`-like border (`--line` darker step), hover `--accent-soft`.
5. **Badges/chips/labels** (`.label`, `.outcome`, `OFFICIAL`/`BACKTEST`/`AI` chips): small, 6–8 px radius, tinted pairs from the new tints
   (official → blue, backtest → amber, AI → violet, status ok → mint). Do not add new badges.
6. **Kickers / page heads** (lines 456–500): magenta → `--accent-strong`, 11 px, 700, `.1em` tracking (DataPilot `.eyebrow`).
7. **Cards and tables**: lighter shadow, `thead` on `--surface-2`, row hover `--surface-2`, podium cards (lines 501–522) with the rank
   numeral in `--line`. Forest-plot and chart chrome use `--line`/`--muted`; series colours untouched.
8. **Links, focus, footer**: links `--accent`; focus ring `3px solid #90a9ff` (dark: `--accent`), offset 3 px; footer on `--bg` with a
   `--line` top rule and `--muted` text.
9. **Colours outside the stylesheet**: `src/arena/site/standings.py:26,98–133` (SVG card chrome `#141a26`, `#545e70`, `#d5d9e2` → new ink,
   muted, line; keep `COLOURS`), `static/og.png` (regenerate from its HTML card in the new look, 1200×630; method in
   `docs/project/DECISIONS.md` ~line 712; size test in `tests/unit/test_site_nav.py:97`). `site_ts/*.ts` has no hex colours — no TS rebuild needed.
10. **Print styles** (line ~984) and `404.html`: check they still read correctly.

## Rules for the implementing agent

- Work on the branch your session names; follow AGENTS 2.2 (plan in PROGRESS, tests, `make check`, tick, commit `T###: …`). Never merge PRs.
- Add the tasks below to `docs/project/TASKS.md` with these "Done when" lines; do not tick one whose checks you did not run.
- CSS and assets first. Change templates only where a class is missing; never change wording, numbers, element ids, URLs or anything
  `site_ts/*.ts`, `tools/a11y/*.js` or a test relies on. Update a test only where the pinned value intentionally changed (fonts); never weaken one.
- No CSS/JS framework, no CDN, no new runtime dependency. Integrity rules untouched: this is presentation only (I5, I7, S12 wording stays).
- Keep `:where(main > .wrap, .game) > :where(* + *)`, `--s-4: 1rem`, `.duo {` and `prefers-color-scheme: dark` in the CSS (pinned by tests).
- Do not edit `.claude/`, `.vscode/` etc. (CLAUDE.md).

## Tasks (next free ids after T591)

- **T592 · Tokens and fonts.** New light/dark tokens, tints, both fonts vendored, Source Serif removed.
  Done when: `test_site_font.py` pins both files; `make check` green; `python scripts/colour_check.py --check` exits 0; fonts recorded in `third_party/fonts.md`, SOURCES, DECISIONS.
- **T593 · Shared chrome.** Header, brand mark, favicon, theme-color, buttons, badges, kickers, cards, tables, links, focus, footer.
  Done when: `make a11y` green (axe light 1200 px and dark 390 px, layout, 24 px targets, budgets).
- **T594 · Home hero and home sections.** Light tinted hero, solid cards, both themes.
  Done when: `make a11y` green; no `rgba(255, 255, 255` or `#fff` text colour left under `.hero*`/`.standings`; `index.html` within its height budget `[3000, 6500]`.
- **T595 · Page sweep.** Leaderboard, a question page, archive, methods, guide, status, lab, recruiters, play, ask, data, value, stack, de, 404, print.
  Remove remaining hard-coded old-palette hex values (`#3b3fc4`, `#10162a`, `#b4237f`, `#1d2350`, `#3b1d4f`, `#c7cbff`, `#9ea4ff`, `#f08bcf`).
  Done when: `grep -nE "#3b3fc4|#10162a|#b4237f|#1d2350|#3b1d4f|#c7cbff" src/arena/site` is empty; `make a11y` green.
- **T596 · Assets and write-up.** `standings.py` SVG chrome, regenerated `og.png`, DECISIONS entry (palette, fonts, contrast numbers),
  CHANGELOG line, before/after screenshots for the owner in the PR description.
  Done when: `make check` and `make a11y` green; `tests/unit/test_site_nav.py` passes; CI green on the push.

## Verification (end to end)

```bash
make setup                                   # .venv from requirements/lock.txt (the planning container lacked joblib, so this is needed)
make check                                   # lint + unit + offline e2e
npm ci --prefix tools/a11y && npm ci --prefix tools/site-ts
make a11y                                    # builds _site_e2e, axe both themes, layout, play, sql, budgets
python scripts/colour_check.py --check
node tools/a11y/shot.js _site_e2e index.html home-1280.png 1280 900     # repeat for leaderboard.html, a questions/* page,
node tools/a11y/shot.js _site_e2e index.html home-390.png 390 800       # methods.html, recruiters.html, play.html; also dark theme
make demo                                    # eyeball at http://localhost:8000 with the theme toggle in all three states
```

Look specifically for: text that disappeared on the now-light hero, the current nav item, chart labels with the new font, table number
alignment, the phone menu, dark theme parity. After the change is on `main` and Pages has deployed: `make smoke-site`.
