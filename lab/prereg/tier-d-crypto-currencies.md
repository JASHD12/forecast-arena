# Pre-registration: the tool-using agents on crypto and currency questions from price history (Tier D)

Experiment id: `tier-d-crypto-currencies`. Registered 2026-11-28, **before the question set is built and before any model call**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). The set is a test set; no
prompt, tool or threshold is chosen on it.

## Why

The live record for crypto (since 2026-11-23) and currencies is tiny (30 resolved crypto questions, 9 of them answered by the language
models; 32 currency questions, 23 answered), and every forecaster scores near the 0.25 coin-flip line, so nothing can be separated yet.
The owner asked (2026-11-28) for a real test of the experimental forecasters on these topics. Daily crypto direction and currency moves
are close to random, so the expected result is that nobody beats the base rate; a pre-registered null result on a large enough set is
still the honest answer to "does an agent help here?". It also checks the skills for crypto and currencies (`crypto-moves`,
`fx-ecb-moves`), which have never been measured.

## Data (built offline from committed fixtures, before the run)

- Crypto: the recorded CoinGecko 365-day history of the five coins (`tests/fixtures/coingecko`), the production `crypto` domain with its
  two templates (`bigmove`, `up`), batch days 2026-07-21 to 2026-11-10 (the first day the `up` template has its 250-day window to the last
  day with a resolved next day).
- Currencies: the recorded ECB reference rates (`tests/fixtures/ecb`), the production `markets` domain, the same batch days.
- Contexts are the as-of contexts of the production domains (no information from after the forecast time, I3); outcomes from the same
  history; `base_rate` is the production base-rate forecaster's probability on the history before the day.
- The `ml` arm is the **replayed** production model of each topic (`CryptoModel`, `MarketsModel`: no fitted parameters, walk-forward by
  construction), written to `...ml-probs.json`; it is a replay, not the live forecaster.
- **Subset:** 60 crypto and 60 currency questions, drawn by `sample_per_topic` (seed 0, round-robin across batch days) from the pool of
  resolved questions, and frozen as the golden file `evals/golden/replay-crypto-markets-history.jsonl` (hash pinned by a test) before the run.

## Arms (identical questions, same model, same tool-call limit of 4)

`agent` (the replay version of the live agent), `agent_skills` r2, `agent_analyst`, plus the replayed `ml` and the base rate.
`agent_quant` is not run: its reference estimate exists only for power and weather and says so for these topics, so it would be `agent`
with another prompt. `agent_committee` is not run (its r3 evaluation failed its rules and its skeptic defect is open). The replay has no
news backend and no retriever (a call is a recorded tool error). The replayed `ml` probabilities are passed to every arm. Token cap
3,500,000 (the electricity and Tier C runs used about 23,000 tokens per question for these three arms, times 120, plus 25%); a question
skipped because the cap ran out is reported as such.

## Hypotheses (per topic; paired day-block 95% intervals on the questions both arms answered)

Confirmatory, eight tests (no multiplicity correction, stated):

- **H-D1**: on crypto and on currencies, `agent_analyst` is not worse than the replayed `ml` (interval of Brier(analyst) minus Brier(ml)
  not entirely above zero).
- **H-D2**: on each topic, `agent_skills` and `agent_analyst` each have a lower Brier than `agent` (interval entirely below zero).
- **H-D3** (the honest question): on each topic, at least one of the three arms has a lower Brier than the base rate (interval entirely
  below zero). Expected: not met.
- **H-D4** (cost): each of `agent_skills` and `agent_analyst` costs at most 1.75 times `agent` per question asked.

## Decision rule and limits

Tier D alone launches nothing and switches nothing off; it informs the live comparison (`lab/prereg/live-agents-comparison.md`), which
decides. All results are published with intervals, sample sizes and per-topic tables, negative ones included. One run, once. Limits: 60
questions per topic over up to 60 batch days, so day-blocks are nearly one question each; replayed tools only (no news); the `ml` arm
is a replay; the history is one year of one market regime.

## Cost

About US$0.40 (three arms at about US$0.003 per question together, times 120, plus longer contexts), worst case about US$0.46 at the token
cap. The lab limit is raised to US$3.50 by the owner's decision of 2026-11-28 (US$2.86 spent before this run); the run is dispatched from
`main` only after the owner has merged the PR that carries it.
