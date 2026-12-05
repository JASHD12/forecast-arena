# 22 · Evaluation engineering around the agent (T497, T499 to T505)

What this is: six small, offline tools that answer "is the agent any good, where does it fail, what does it cost, and can it be trusted with a database?"
Every number comes from a committed result file built by code; nothing here changes a live forecaster (I4, I8). Ideas taken from the OpenAI Cookbook (index
read 2026-12-05, pages listed in `docs/SOURCES.md`); we use our own client and harness, no new dependency.

## The pieces

| Piece | Question | Where | What it shows today |
|---|---|---|---|
| Improvement loop (T497) | Can a prompt edit be accepted by a rule fixed in advance? | `lab/improve_loop.py` | Verified offline; the paid round waits for the owner (H82). |
| Pareto frontier (T499) | Which arms are not beaten on both cost and Brier? | `lab/pareto.py` | Compared only on the same question set; 20 of 34 points on a frontier. |
| Macro evals (T500) | Which kinds of questions cost the agent most? | `lab/macro_evals.py` | Clusters follow the topic, not an agent failure mode. |
| Tool evals (T501) | Do the agent's tools work? | `lab/tool_evals.py` | `estimate_probability` and `search_news` fail often in the stored traces. |
| Claim checks (T502) | Is what the rationale says true? | `lab/claims.py` | 31 supported, 3 contradicted, 2 unverifiable for the `agent`; precision unknown until labelled (H83). |
| SQL analyst (T503) | Can a model query the ledger safely? | `lab/sql_analyst.py` | The guard rejects 29 attack strings; the harness scores 40/40 with a scripted oracle; no model arm yet (H84). |
| Spend controller (T504) | Can one run be held to a dollar cap? | `llm/spend.py` | Worst case reserved before each call; refused at the cap; unknown price refused. |

## Why this way

- **Ground truth, not a model grading a model.** Forecasts resolve, so the improvement gate, the claim check and the SQL eval are all decided by outcomes or by
  executing code, never by a second model's opinion.
- **The model proposes, code disposes.** The reviewer may only return prompt text; the SQL guard uses DuckDB's own parser; the spend controller refuses
  before the call is made. Model output is data (S11).
- **Pre-registration where there is a decision rule** (`agent-improve-r1`, `macro-evals-r1`, `claims-r1`, `sql-analyst-r1`), written before the first run.
- **Honest negatives.** The clusters are topic-driven (hypothesis not met), tools fail, 3 claims contradicted: all published, none tuned away (I8).

## What was rejected

The Agents SDK, Promptfoo and HALO (new dependencies for work the harness already does); a visitor-facing SQL box (visitor input would need a data-protection
review); tuning the claim parser on the live claims (a new round, not an edit); vectorised or "smart" cost guesses (an unknown price is refused).

## Ten questions an interviewer may ask

1. *Why is the Pareto frontier only drawn within one question set?* Brier on different questions is not comparable; points are grouped by golden-set hash and size.
2. *How do you know the clusters mean anything?* Silhouette 0.479 says the structure is real; reading them shows it is the topic. The hypothesis that they are failure modes was not met, and we say so.
3. *Why does the improvement gate need an interval and not just a lower mean?* A mean difference on a few hundred correlated questions is noise; the paired day-block interval must stay below +0.005.
4. *What stops the reviewer from cheating?* It can only change one prompt file; the answer-format paragraph and length are checked by code; it never sees the validation or test outcomes.
5. *Why can the claim checker be wrong?* It reads a number and a metric word out of a sentence; "about 377" against 374.09 counts as contradicted. That is why precision is "unknown" until 30 labelled claims exist.
6. *How is the SQL guard safe if the model is adversarial?* One statement, a SELECT by DuckDB's parser, four tables, no table or file functions, a row and time limit, and external access switched off on the connection (defence in depth).
7. *Why execution accuracy and not string match?* Different SQL can be right; equal result sets are the test. It does not prove the question was understood, which is stated as a limit.
8. *What does the spend controller do that the token cap does not?* It caps dollars: input and output prices differ by model and cache writes cost more, so tokens are a poor proxy. Unknown usage stays charged at the worst case.
9. *What would you do with the first real round?* Run it once, publish whatever it shows, and never re-run on the same test split.
10. *What is not done?* Model arms of the SQL analyst, the 30 claim labels, the paid improvement round, and a Pareto chart on the Lab page (the SVGs and cards exist).

## Result (2026-12-05)

- Improvement loop `agent-improve-r1` (T498): three iterations, two invalid proposals, one candidate rejected (validation Brier +0.0041 against the current prompt, interval [-0.0049, +0.0131]); the test set was not used and no prompt is merged. Cost US$0.1767. A negative result, published as such.
- SQL analyst, `api` arm (T503b): 34 of 40 correct (85.0%), 3 queries rejected by the guard, cost US$0.0079. The oracle arm is a harness check only.
