# Architecture decision records

Short records of the main design decisions, distilled from `docs/project/DECISIONS.md` (the full log, with the original dates). Nothing here is decided anew.

| # | Decision | Date |
|---|---|---|
| 0001 | [The ledger is a git branch with a hash chain](0001-ledger-on-a-git-branch-with-a-hash-chain.md) | 2026-11-12 |
| 0002 | [A forecast written after the lock is invalid](0002-forecast-before-truth.md) | 2026-11-12 |
| 0003 | [All forecaster data goes through an as-of gateway](0003-as-of-gateway.md) | 2026-11-12 |
| 0004 | [Compare on a common question set with a day-block bootstrap](0004-common-set-and-day-block-bootstrap.md) | 2026-11-12 |
| 0005 | [The official record starts after five clean days](0005-official-start-rule.md) | 2026-11-13 |
| 0006 | [A failed forecaster records a skip, never 0.5](0006-skip-instead-of-a-guess.md) | 2026-11-12 |
| 0007 | [LLM spend has hard daily caps and no hidden retries](0007-budget-caps-without-hidden-retries.md) | 2026-11-12 |
| 0008 | [A new model is promoted only by a written rule](0008-promotion-by-rule.md) | 2026-11-12 |
| 0009 | [Scheduled jobs run from a `stable` branch](0009-stable-branch-for-scheduled-jobs.md) | 2026-11-12 |
| 0010 | [A static site with no third-party requests](0010-static-site-without-third-party-requests.md) | 2026-11-12 |
| 0011 | [Experiments are pre-registered before they run](0011-pre-registration.md) | 2026-11-21 |
| 0012 | [Code written by AI coding agents under written rules](0012-code-written-by-agents-under-rules.md) | 2026-11-12 |
