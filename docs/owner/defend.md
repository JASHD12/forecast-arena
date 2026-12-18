# Defending this project in an interview (owner guide)

You specified this project (`docs/SPEC.md`, `AGENTS.md`); an AI coding agent implemented it under those rules, and you reviewed
and merged every pull request. Say that first; it is a real skill (specifying, steering and auditing an agent). Then be able to
explain every item below without notes. All paths are in this repository.

## Five decisions you must be able to defend

1. **As-of gateway** (`src/arena/sources/`, SPEC 7.0): a forecaster only sees data available at its forecast time. Why: a backtest
   or live score is meaningless if the model can see the future. Alternative rejected: filtering by date inside each model.
2. **Brier score and day-block bootstrap** (`src/arena/scoring/stats.py`): a proper score for probabilities; questions of one day are
   correlated, so the interval resamples whole days. Be able to write the Brier score from memory.
3. **Hash-chained, append-only ledger** (`src/arena/ledger/`): a forecast written after its question locked is detectable. Rejected:
   a database you can edit.
4. **Pre-registration** (`lab/prereg/`): the hypothesis, splits and decision rule are committed before the first run; negative results
   are published (the committee and the QLoRA fine-tune did not help).
5. **Flag-off staging** (`src/arena/config.py`): a new forecaster is evaluated offline first and goes live only as a new, visible
   version (I8: no tuning on the live record).

## The euro-value study (your headline)

- Question: what is a forecast of tomorrow's hourly German day-ahead prices worth to a load that must commit before the auction?
  Files: `lab/prereg/decision-value-r1.md`, `src/arena/backtest/power_profile.py`, `src/arena/decision/`, `src/arena/backtest/decision_value.py`,
  result `evals/results/lab-decision-value-r1.json`, demo `value.html`.
- Be able to say: spot energy only (no VAT, fees, taxes); illustrative devices; yesterday's prices are the hard baseline;
  perfect foresight is an upper bound; a household on a dynamic tariff sees tomorrow's prices after the auction, so no consumer saving is claimed.
- Whiteboard set (write each in 15 minutes from memory): the Brier score; the day-block bootstrap; `cheapest_hours` (exercise O2 below).

## The transformer and the capped search

- Question: can a small transformer written from scratch match LightGBM on tomorrow's hourly prices, and does a capped search help?
  Files: `src/arena/lab/tsfm/`, `src/arena/lab/autoresearch.py`, `lab/prereg/tsfm-own-r1.md`, `lab/prereg/autoresearch-r1.md`,
  results `lab-tsfm-own-r1.json`, `lab-autoresearch-r1.json`, explainer 25.
- Be able to say: better pinball, worse coverage, a tie in euros; the search gained on validation and not on the test year (selection optimism);
  one series and 446k parameters, so no claim against foundation models.
- Off-policy evaluation (`lab-ope-r1.json`, explainer 26): doubly robust and self-normalised estimates beat plain weighting; the direct model had the lowest error.

## 20 questions you should expect (short honest answers, with where to look)

1. *Did you write this code?* The specification, the rules and every review were mine; an AI coding agent wrote most of the code under
   `AGENTS.md`. I wrote `cheapest_hours` myself (see the exercise). `README.md`, "How it was built".
2. *What is the as-of gateway?* Decision 1 above.
3. *Why Brier and not accuracy?* It rewards calibrated probabilities; accuracy ignores confidence. `scoring/`.
4. *What does the interval mean?* A 95% day-block bootstrap interval of the mean; if it includes zero, no difference is shown.
5. *Why can the base rate beat a model on Brier and yet the alerts are the same?* `audit.html`: decisions depend on a threshold, not on the score.
6. *What did the model beat in the euro study, and by how much?* `lab-decision-value-r1.json`: read the numbers, then the caveats.
7. *Why not claim savings for consumers?* They see tomorrow's prices after the auction; the forecast only matters for commitments before it.
8. *Why a linear programme for the battery?* One day, 24 hours, power and capacity limits and losses make it a small LP; `decision/schedule_reference.py`, tested against brute force.
9. *Why 13 quantiles?* They let the risk policy use a mean and a spread; sorted so they never cross (`power_profile.py`).
10. *How did you avoid leakage in the profile model?* Features use day B and earlier only; a test changes the target day's prices and checks nothing moves.
11. *Why were 23/25-hour days left out?* Two a year; handling the repeated hour correctly is not worth the risk in a first study; counted and stated in the result.
12. *What is pre-registration worth if you can edit it?* It is a committed file with a hash stored in the result; any change is visible in git.
13. *What was your negative result?* Committee of agents; QLoRA fine-tune; news tone; the first improvement-loop round (`docs/lab/`).
14. *Why a hash-chained ledger?* Decision 3.
15. *How do you keep LLM cost under control?* `arena.llm.spend` (USD reservation per call), daily token caps, the lab budget file checked in `make check`.
16. *What runs on AWS and what does it cost?* `aws.html`, `docs/AWS_COSTS.md`; keyless OIDC; US$10 monthly cap with a deny action.
17. *How is the site tested?* Link check, accessibility job, Node parity tests for the browser code (`tests/unit/test_charging_parity.py`).
18. *What would you do with more time?* Intraday/15-minute products, a live shadow plan scored daily, own time-series foundation model (handover Part A).
19. *What are the limits of this project?* One market, one test year, few live days; "too early to tell" is stated on the site.
20. *What did you learn?* Write your own answer; keep it specific (for example: a score and a decision metric can disagree).

## Exercise O2: write `cheapest_hours` yourself

Open `src/arena/decision/schedule.py`. It currently re-exports the reference `cheapest_hours` from `schedule_reference.py`.
1. Read `tests/unit/test_decision_schedule.py` (the three `cheapest_hours` tests and the brute-force test).
2. In `schedule.py`, delete `cheapest_hours` from the import and write your own function with the same signature
   `(prices, need_kwh, power_kw, start, end) -> list[float]` (energy per hour; cheapest hours first at full power, the last one partly;
   ties go to the earlier hour; raise `ValueError` if the window is too short).
3. Run `pytest tests/unit/test_decision_schedule.py tests/unit/test_decision_value.py -q`, then `make check`.
4. Commit under your own name on a `claude/` or your own branch. Then say in `README.md` ("How it was built") which function you wrote.
