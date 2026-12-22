# 28 - Making the work readable: README, site structure and code quality

What changed in the polish plan (T569 to T591, `docs/project/handoff/readme-site-code-polish.md`), why it was done this way, what was rejected, and the questions an interviewer is likely to ask. No feature, model or forecaster was added and nothing on the live record changed; the numbers below are not typed, they come from the files named.

## 1. Proving that a refactor changed nothing (`scripts/golden_hash.py`)
Every structural change was proved byte-identical: the script runs the offline schedule (`run_schedule` from `tests/e2e/test_e2e.py` on a fixed clock) and builds the site with a constant site URL, then prints one SHA-256 over the ledger files and one over the site files (sorted path plus bytes). It was first run twice with different `PYTHONHASHSEED` values to show the untouched code repeats. The ledger hash is the same at the first and the last commit of the plan; the site hash changed only in the commits that changed pages on purpose. Rejected: snapshot tests of single pages (they miss everything not snapshotted).

## 2. The dependency rule (`src/arena/layers.py`, `tests/unit/test_architecture.py`)
Packages sit in layers, from types and leaf helpers at the bottom to the site, API and CLI at the top; the table lives in `src/arena/layers.py` and `docs/DESIGN.md` shows it. A test reads every import with `ast` and fails on an upward one or on live code importing the lab. Prices, names and the official start moved down to the layer that owns them. No new dependency: the test is plain Python.

## 3. Splitting the two big files (`site/pages/`, `cli/labcmds/`)
`build_site` was one 560-line function; it is now a `SiteContext` (ledger views, scored records, settings) and one module per page family, with `build_site` under 60 lines. The 1,706-line lab command file became one module per lab area. A snapshot of the whole command tree (`tests/fixtures/cli_tree_snapshot.json`) was recorded before the split and is equal after it.

## 4. Long functions and size limits (T585)
`morning`, `weekly`, `run_checks`, `evals.run.run` and `create_app` were split into steps and routers; the clock is read in the same order (tests use ticking clocks), and the OpenAPI document is byte-equal. Ruff now enforces complexity 12, 8 arguments and 60 statements. The existing offenders carry an inline `noqa` and are named in `pyproject.toml`; a test keeps the two equal and caps the list, so it can only shrink.

## 5. Types and wider lint (T586, T587)
The whole package passes every `--strict` mypy flag (T630; the core packages came first, T586); the main pages build `TypedDict` values. Ruff also runs the simplify, comprehension, return, pathlib, print, blind-except, security and pytest families. Four rules were not adopted, each with its reason in `pyproject.toml`; the remaining exceptions are inline on the line they excuse.

## 6. Invariants as properties (T588)
`tests/unit/test_properties.py` tests the seven invariants on generated data: a repeated append is refused and leaves the file byte-equal; a reorder or edit of a sealed file fails verification; the paired Brier difference is antisymmetric; the interval contains its estimate; Holm keeps the order and stays within the raw value and 1; the as-of gateway returns nothing published after the as-of time; question generation does not depend on the order data arrived in.

## 7. The website (T570 to T583)
Five menu items instead of 24, an "All pages" page, a sitemap, canonical links and one description per page. The home race chart was empty because it required every forecaster, experimental ones included, to answer a question; it now plots the headline group (`scoring.boards.COMMON_GROUP`). Long pages became an index plus detail (one page per lab experiment, tables over 15 rows folded); `tools/a11y/budget.js` fails `make a11y` when a page passes its height or weight budget. The About page leads with the role and three generated proof tiles; four role pages map what a posting asks for to a page, a generated number and a code link. A colour-vision check (`scripts/colour_check.py`) keeps the forecaster colours apart under simulated colour blindness.

## 8. Workflows (T590)
One composite action replaces the copies of the Python setup, and every third-party action is pinned to a full commit SHA with its tag in a comment (GitHub's hardening guide). The six workflows that check out `stable` keep their own pinned setup step: a local action is read from the checked-out tree, and `stable` lags `main` until promotion, so a scheduled run right after a merge would otherwise fail.

## 9. What was not done, and why
The unit tests were not moved into folders: a pre-registration and a committed result file cite their paths, and those are never edited after the fact. `tests/README.md` has a generated map by package instead. Mutation testing and a personal site are proposals for the owner.

## Ten questions
1. **How do you know a refactor of this size changed nothing?** Two hashes over the full offline run, before and after each structural commit; the command-tree snapshot for the CLI; the OpenAPI document for the API. A refactor that changed a byte was not committed as a refactor.
2. **Why not just rely on the tests?** Tests check what someone thought to check. A hash over every output file checks everything the system writes, including things no test names.
3. **Why a hand-written layer test and not a tool?** It is about eighty lines with `ast`, adds no dependency, and its rule lives in one table that `docs/DESIGN.md` shows.
4. **Why allow exceptions to the size limits at all?** Turning the rule on with zero exceptions would have meant rewriting fifty functions in one commit without a byte-identity proof for each. The list is named and capped, so new code cannot add to it.
5. **Why strict typing only for the core?** The core is what the record's integrity depends on and it was already nearly clean. The site and lab layers pass the default checks; widening strictness is incremental work.
6. **What does a property test find that an example test does not?** Inputs nobody wrote down: generated series, as-of times and file edits. Each property runs on 25 to 100 generated inputs per run, new ones each time the seed changes.
7. **Why fold tables instead of deleting content?** Every number stays reachable (I5) and printable; the first screen shows the summary a reviewer needs, the detail is one click away.
8. **Why pin actions to SHAs?** A tag can be moved to different code; a commit SHA cannot. The tag in the comment keeps the pin readable and updatable.
9. **Why did the race chart go empty, and how is that prevented now?** The common-set rule took every forecaster in the records, so one forecaster that answered few questions emptied the intersection. It now uses the same headline group as the leaderboard, and a test adds a late joiner and checks that the chart does not shrink.
10. **What would you do next?** Shrink the size-limit list, widen strict typing layer by layer, add Dependabot for the pinned actions, and measure the site budgets on the live ledger in CI rather than on the offline run.
