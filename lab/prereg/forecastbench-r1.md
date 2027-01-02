# Pre-registration: Forecast Arena on ForecastBench, round of 3 January 2027 (forecastbench-r1)

Experiment id: `forecastbench-r1` (T661 to T663). Registered 2026-12-31, **before any paid call and before the questions of the round exist**.
Evaluation only (SPEC 17): it writes nothing to the ledger and changes no live forecaster, prompt or threshold (I4, I8).

## Why

The live record compares forecasters of this project with each other. [ForecastBench](https://www.forecastbench.org/) is a public benchmark run by
others: it asks every participant the same questions, publishes them on the due date, resolves them itself and ranks the entries. The question
is how a simple classical method, Claude, and the average of the two compare there.

## Three sets (the most one round allows)

| Set | Uploaded under | Data questions | Market questions |
|---|---|---|---|
| `classical` | the anonymous number | base rates of earlier rounds for ACLED and SerpApi, 0.5 for every other source | the market value printed in the question file |
| `llm` | the anonymous number | Claude Opus 5.6, one call for all dates, no tools | one Claude model with web search |
| `ensemble` | the anonymous number (planned: Forecast Arena) | the average of the two above in log-odds, equal weights | the same |

*(Corrected on 31 December 2026, before the round and its questions: the benchmark registers a project under its own name only with its own
domain and an email address on it, which this project does not have. So all three sets are uploaded under the project's anonymous number. Models,
prompts, rules, caps and marks are unchanged.)*

- Claude: effort `medium`, at most 6,000 output tokens, prompt `forecastbench-r1` in `src/arena/external/forecastbench/llm.py`, at most 2 searches
  per market question. A badly formed answer is asked once more.
- The base rates are frozen on 2 January 2027 from a fresh copy of `forecastingresearch/forecastbench-datasets` with `--asof 2027-01-03`; the commit
  of that copy is added below before the real run. Which sources use them was chosen on rounds up to 2 August 2026 and does not change.
- Market values come from the question file only. No exchange or market API is called (S1).

**Backtest of `classical`** (Brier score; always saying 50% scores 0.25). Rounds from September 2025 to 2 August 2026, on which the rule was chosen:
data 0.2139, markets 0.1033. Rounds from 16 August to 20 December 2026, looked at once: data 0.2187, markets 0.1588. The rule is not tuned further.

## Which model answers the market questions: cost decides, never the answers

Two pilots of 20 questions on the finished round of 20 December, one per model, at most US$5 each. Claude may know answers of that round, so only
the format, the number of searches and the projected cost are read. No score of a pilot is computed.

1. Claude Opus 5.6, if its pilot projects at most **US$44** for the whole round.
2. Otherwise Claude Sonnet 5.6, if its pilot projects at most US$44.
3. Otherwise Claude Sonnet 5.6 with at most 1 search.

The limit is US$44 and not the cap of US$50, because the cap holds back the worst case of the questions in flight (up to about US$3.40) and a
projection from 20 questions is rough. A run that hits the cap would leave questions without an answer.

## Missing answers

A question that Claude does not answer is stored with its reason, and takes the classical value in `llm` and `ensemble`; the number is reported. If
Claude answered under 95% of either kind, only `classical` is uploaded. A stopped run may be continued with the money left, never by loosening this.

## Names on the leaderboard (they cannot change later)

Built by code from the models that answered (`model_names` in `submission.py`): `base rates and market price, no language model`;
`Claude Opus 5.6 (data) and <market model> with web search (markets)`; `ensemble (base rates, market price, <the Claude models>)`.

## What will be said

*(Corrected on 31 December 2026, before the round: since 3 December the benchmark shows no rank for anonymous entries, only their scores in its
data repository. With the anonymous entry described above, **none of the three sets can get a rank**, and none will be claimed. The marks below
stay and are read against the benchmark's own score, only if it gives anonymous entries a score on the scale of the public leaderboard; if it
does not, that is said and no mark is used.)*

The scores of all three sets are published as found, when the benchmark shows them (about 50 days after the round, so about
22 February 2027), with their intervals if it gives them. Marks fixed now, from the leaderboard read on 30 December 2026 (higher is better): the
public median 62.2 is the target and 64 is a stretch; `claude-opus-5-5-max-web-search` has 66.1, the superforecaster median 67.3 and the naive
forecaster 57.1.

- Above 62.2: "better than the median of the public on this benchmark, one round".
- From 57.1 to 62.2: "better than the naive forecaster, below the median of the public".
- Below 57.1: "worse than the naive forecaster".
- `ensemble` is said to beat a part only if the benchmark's own comparison or interval supports it; one round is a small sample.

## Limits and cost

One round, one prompt, one set of models. The pilots saw 20 questions of an earlier round. At most US$55 for everything (US$10 pilots at the caps, about
US$4 expected; the round gets what is left, at most US$50), inside the lab limit of US$100 (DECISIONS 2026-12-31). The owner registers and uploads.

## Added before the real run

- Anonymous number: (to be added when the organisers send it, before the real run)
- Commit of the datasets copy: `e41f8105153a218184a47f04c4b4f712dcc9697a` (added on 2 January 2027). The table frozen from it with
  `--asof 2027-01-03` has 49 rates from 9,951 earlier answers, the same number of answers and the same rates as the table of 31 December 2026.
- Pilot costs and the market model chosen by the rule above (added on 31 December 2026): Opus 5.6 cost US$1.09 for 20 questions and projects
  US$34.03 for a round like that of 20 December (run 52872861491); Sonnet 5.6 cost US$0.71 and projects US$21.00 (run 52872845002). All 40
  answers had the right format; no pilot was scored. The rule chooses **Claude Opus 5.6**, 2 searches. Limit of the projection: it rests on
  7 market and 13 data questions.
