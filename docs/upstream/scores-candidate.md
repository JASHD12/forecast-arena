# Upstream candidate: `scores` (note for the owner; nothing is posted)

`scores` is an open-source Python package for verification of forecasts. A possible contribution is
a documented, tested example for **common-case selection**: computing a Brier score only on cases
where every compared model issued an on-time forecast.

## Steps if you decide to go ahead (owner only; the agent opens no issue or pull request)
1. Read the project's contributing guide and licence; check whether the example already exists.
2. Reproduce the four-case fixture of `examples/forecast-audit/` with `scores` (raw Brier on the
   three on-time cases: 0.213333 versus 0.28 for the reference).
3. Open an issue describing the use case before any code.

## Honest note
This repository's tool is independent and standard-library only; an upstream example would not
replace it.

## Checked 2026-12-15 (T552; read from the project's own pages, see `docs/project/SOURCES.md`)

- Licence Apache-2.0; pull requests go to the `develop` branch of a fork; opening an issue first is
  suggested, not required; questions go to GitHub Discussions.
- A new metric needs xarray support, full unit-test coverage, a tutorial notebook and Google-style
  docstrings with references. Pre-commit runs `ruff check`, `ruff format` and `ty`.
- **AI use must be declared in the pull request, and a human must understand and be able to
  explain all of the code.** This fits the plan: the contribution is written by you, by hand.
- `scores` already has a Brier score, a block bootstrap (`scores.processing.block_bootstrap`), an
  isotonic reliability fit, Murphy diagrams and a Diebold-Mariano test, so a new metric from this
  project would duplicate it. The common-case selection example above is still a candidate.

### Small first contributions to look at (open on 2026-12-15; check they are still free)

| Issue | Why it suits you |
|---|---|
| [#477](https://github.com/nci/scores/issues/477) Add the MathJax equation to the Diebold-Mariano docstring | you use this test in the read-out (`arena.scoring.stats.diebold_mariano`) |
| [#468](https://github.com/nci/scores/issues/468) MathJax equation for the Murphy score docstrings | ties to the Murphy decomposition on the Calibration page |
| [#1138](https://github.com/nci/scores/issues/1138) Use numpy `Generator` for the block bootstrap | the same change this project's bootstrap already uses; labelled high priority, so ask on the issue first |

These are labelled "good first issue" except #1138; the agent did not check their comments or
linked pull requests. Comment on the issue before starting, declare AI use if any, and keep the
pull request small.
