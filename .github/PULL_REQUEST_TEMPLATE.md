## What and why

<!-- One or two sentences. Name the task ids (T###). -->

## How it was checked

- [ ] `make check` (lint, unit tests, offline end-to-end run)
- [ ] `make a11y` if the site changed (axe, layout, game, SQL explorer)
- [ ] `python scripts/golden_hash.py` before and after, for a change that claims no behaviour change
- [ ] Generated files regenerated (`--check` of the generator passes)

## Integrity (AGENTS.md section 4)

- [ ] No forecast after its lock time; the ledger is only appended to
- [ ] No live model, prompt or threshold changed because of a live result
- [ ] Every number shown is computed from the ledger or a committed result file
