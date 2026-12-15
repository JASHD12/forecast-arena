# Pre-registration: the read-out of the live record (r1 at 30 official days, r2 at 60)

Experiment id: `live-readout`. Registered 2026-12-15, when the ledger had **21** official batch days with resolved
forecasts (checked by `arena.analytics.readout.readout`, which returns only the day count while a window is incomplete).
Code: `src/arena/analytics/readout.py`, tests `tests/unit/test_readout.py`. Task T546.

Honest note on blindness: the public leaderboard has shown running scores every day since 2026-11-23, so this
registration does not hide the data. What it fixes in advance is **the analysis**: the window, the questions, the pairs,
the statistics and the words used for each outcome, so the result cannot be chosen after seeing it.

## Question

When forecasting tomorrow's public data, does an LLM agent with tools beat a classical gradient-boosted model, live,
with every forecast locked before the answer exists?

## Window and questions

- **r1:** the first 30 official batch days (on or after the official start 2026-11-23, rehearsal excluded) that have
  resolved forecasts. **r2:** the first 60. Days are counted from the ledger, not from the calendar; a missed day is not
  in the window and the window extends to the next day with data. Each window is fixed once complete: later days
  never change it.
- **Questions:** the common set of SPEC 10, every question that all four common-group forecasters (`base_rate`, `ml`,
  `llm_context`, `agent`) answered and that resolved and was not voided. Skips are counted, never filled (I6).
- **Topics:** every topic present in the common set (electricity, weather, Wikipedia attention, exchange rates, crypto).

## Pairs (negative difference favours the first)

| Id | Pair | Role |
|---|---|---|
| H-R1 | `agent` against `ml` | primary: the research question |
| H-R2 | `llm_context` against `ml` | an LLM with the same data, no tools |
| H-R3 | `ml` against `base_rate` | sanity: the classical model beats the base rate live |

## Statistics

- Paired Brier difference on identical questions, day-block bootstrap, 2000 replicates, seed 20261112, 95% interval
  (SPEC 10, `arena.scoring.stats.paired_brier_difference`).
- Diebold-Mariano test on the daily mean loss differences with the Harvey-Leybourne-Newbold correction
  (`arena.scoring.stats.diebold_mariano`).
- **Multiplicity:** Holm-Bonferroni over each family: the three overall pairs are one family; the per-topic pairs
  (three pairs times the topics present) are a second family.
- **Labels:** *supported: X is better* only when the interval excludes zero **and** the Holm-adjusted p-value is below
  0.05; otherwise *no difference shown*. Overall with fewer than 300 common questions, or a topic with fewer than 30,
  is *too early to tell*. A difference whose daily series has zero variance gets no p-value and is never called
  supported. This is stricter than the site's wording rule (interval alone) and does not change SPEC 10; the site keeps
  its own rule.

## What each outcome will be called

- H-R1 supported for `agent`: "In the first N official days, the LLM agent beat the classical model on the common set
  by D [L, H]." Per-topic results are reported as they come out, with the overall result first.
- H-R1 supported for `ml`: "The classical model beat the LLM agent." This is a valid result and is published the same way.
- No difference shown: "In the first N official days the data cannot tell the agent and the classical model apart",
  with the interval, and the r2 date.
- H-R3 not supported is reported first and plainly, because it would question the whole comparison.

## What will not happen

No change to a forecaster, prompt, threshold or topic because of this read-out (I8). No second look at r1 with other
days, pairs or statistics; any further analysis is labelled exploratory. The read-out goes into
`docs/report/` through `scripts/tech_report.py` and the README links it.

## Limits

One vendor's models; few independent days (30, then 60); topics with few questions per day have wide intervals; a
regime change inside the window is possible; the common set is the LLM sample of questions, not every question.
