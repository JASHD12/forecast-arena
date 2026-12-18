# The tool-using agents on crypto and currency questions (replay from price history)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-tier-d-crypto-currencies.json`, created 2026-11-28T20:25:27.996308+00:00.

Why companies use it: Daily crypto direction and currency moves are close to random; whether tools, skills or a reference model add anything there is a test of honesty as much as of accuracy. (anthropic-tool-use)

| Variant | Questions | Brier | Log score | ECE | US$ per 1,000 |
|---|---|---|---|---|---|
| agent / crypto | 59 | 0.2415 | 0.6753 | 0.1129 | - |
| agent_skills / crypto | 59 | 0.2304 | 0.6512 | 0.1163 | - |
| agent_analyst / crypto | 59 | 0.2251 | 0.6409 | 0.1028 | - |
| ml (replayed model) / crypto | 59 | 0.226 | 0.6432 | 0.1044 | - |
| base_rate / crypto | 59 | 0.2599 | 0.713 | 0.1253 | - |
| agent / currencies | 60 | 0.2677 | 0.733 | 0.094 | - |
| agent_skills / currencies | 60 | 0.2706 | 0.7403 | 0.1787 | - |
| agent_analyst / currencies | 60 | 0.27 | 0.7347 | 0.0952 | - |
| ml (replayed model) / currencies | 60 | 0.2719 | 0.7386 | 0.0909 | - |
| base_rate / currencies | 60 | 0.252 | 0.6971 | 0.058 | - |
| agent / all | 119 | 0.2547 | 0.7044 | 0.0624 | 0.6585 |
| agent_skills / all | 120 | 0.2523 | 0.6996 | 0.0996 | 1.2371 |
| agent_analyst / all | 120 | 0.25 | 0.6931 | 0.0692 | 0.8923 |

- agent_skills (crypto) minus agent (crypto): Brier difference -0.0111, 95% interval [-0.0205, -0.0015] over 59 questions (interval excludes zero).
- agent_analyst (crypto) minus agent (crypto): Brier difference -0.0164, 95% interval [-0.0262, -0.0075] over 59 questions (interval excludes zero).
- agent (crypto) minus ml (crypto): Brier difference +0.0155, 95% interval [+0.0062, +0.0257] over 59 questions (interval excludes zero).
- agent (crypto) minus base_rate (crypto): Brier difference -0.0183, 95% interval [-0.0399, +0.0024] over 59 questions (interval includes zero).
- agent_skills (crypto) minus ml (crypto): Brier difference +0.0043, 95% interval [-0.0064, +0.0168] over 59 questions (interval includes zero).
- agent_skills (crypto) minus base_rate (crypto): Brier difference -0.0295, 95% interval [-0.0499, -0.0101] over 59 questions (interval excludes zero).
- agent_analyst (crypto) minus ml (crypto): Brier difference -0.0010, 95% interval [-0.0027, +0.0006] over 59 questions (interval includes zero).
- agent_analyst (crypto) minus base_rate (crypto): Brier difference -0.0348, 95% interval [-0.0580, -0.0131] over 59 questions (interval excludes zero).
- agent_skills (currencies) minus agent (currencies): Brier difference +0.0029, 95% interval [-0.0147, +0.0205] over 60 questions (interval includes zero).
- agent_analyst (currencies) minus agent (currencies): Brier difference +0.0023, 95% interval [-0.0132, +0.0179] over 60 questions (interval includes zero).
- agent (currencies) minus ml (currencies): Brier difference -0.0042, 95% interval [-0.0209, +0.0126] over 60 questions (interval includes zero).
- agent (currencies) minus base_rate (currencies): Brier difference +0.0157, 95% interval [-0.0242, +0.0522] over 60 questions (interval includes zero).
- agent_skills (currencies) minus ml (currencies): Brier difference -0.0013, 95% interval [-0.0209, +0.0183] over 60 questions (interval includes zero).
- agent_skills (currencies) minus base_rate (currencies): Brier difference +0.0186, 95% interval [-0.0161, +0.0519] over 60 questions (interval includes zero).
- agent_analyst (currencies) minus ml (currencies): Brier difference -0.0019, 95% interval [-0.0047, +0.0007] over 60 questions (interval includes zero).
- agent_analyst (currencies) minus base_rate (currencies): Brier difference +0.0180, 95% interval [-0.0145, +0.0506] over 60 questions (interval includes zero).

- Run eval-20261128T202527 of llm-eval.yml on replay-crypto-markets-history.jsonl (120 questions, 60 crypto and 60 currency questions built offline from the recorded CoinGecko and ECB history for batch days 2026-07-21 to 2026-11-10); a replay from price history, labelled evaluation, never the live record.
- `ml` is the replayed production model of each topic (no fitted parameters, walk-forward by construction), not the live forecaster; the base rate is the production base-rate forecaster on the history before each day. The replay has no news backend and no retriever; the `ml` probabilities were passed to every arm. `agent_quant` and `agent_committee` were not run (pre-registered).
- Versions: agent `claude-haiku-5-5|prompt-v1-c431eac3ad4a|tools-4|out-1024`; agent_skills `claude-haiku-5-5|prompt-v1-03d70e91e0e5|tools-4|out-1024|quant-r2|skills-r2-9fd4d88f`; agent_analyst `claude-haiku-5-5|prompt-v1-c34fe4efced0|tools-4|out-1024|analyst-r1`.
- Skips per arm: agent {'parse_failure': 1}; agent_skills none; agent_analyst none. Tokens used 2,517,906 of the cap of 3,500,000.
- Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals on the questions both answered; negative means the first is better. Topic in brackets.

## What this does and does not show

- 60 questions per topic, nearly one per batch day, over one year of one market regime; one run, one sample of the models' answers; eight confirmatory tests, no multiplicity correction.
- Replayed tools only (no news, no retriever) and a replayed `ml`; no arm was tuned on the set.
- A replay result alone launches or switches off nothing; the live comparison decides.

Paid-call cost: US$0.33.
