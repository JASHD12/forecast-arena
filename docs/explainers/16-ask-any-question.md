# Explainer 16 · Ask any question: estimates, a trained selector and a router

Phase: Part 6 of the backlog (T430 to T434, T455 to T459). Owner request 2026-12-03.

## What was asked, and what was built

The owner wanted visitors to type their own next-day question on the five topics ("Will Bitcoin be above $95,000 tomorrow?") and get the most accurate answer the project can give, at zero running cost. Two decisions came with it: custom thresholds are allowed as labelled estimates (this reverses the 2026-11-22 decision in explainer 10), and the choice of forecaster must be a trained, pre-registered selector, not a hand-written rule. A router was added to the request later the same day.

Built, all static (JSON plus JavaScript on GitHub Pages, no server, no model call, nothing typed is stored or sent):

1. **Distribution parameters.** The `ml` forecast now also publishes `meta["dist"]`: power quantiles with the Platt map, a normal for weather, a Student-t return distribution for crypto and currencies. The probability itself is unchanged and a test proves it is byte-identical.
2. **Estimate formulas** in Python (`arena.lab.estimates`) and in the browser (`chat.ts`), tested against each other to 1e-6. The Student-t tail needs the regularised incomplete beta, which the page implements itself.
3. **A selector** (`arena.lab.selector`): per domain and template, each forecaster's Brier shrunk toward its domain mean, refitted for every batch day on questions at least two days old.
4. **A calibration replay** of the estimates (`arena.lab.estimates_eval`): five thresholds per resolved question at the model's own quantiles, so the thresholds are not chosen with hindsight.
5. **A router**: an intent (refuse, estimate, lookup, board, docs, decline), the model chosen, the reason, shown as a route trace under every answer. A TF-IDF logistic regression was trained and exported as JSON; the guard regexes stay a hard override.

## How an answer is made

The question goes through the guard first (finance, advice and personal questions are refused and nothing undoes that). The router then parses topic, entity, comparator, threshold and day. An exact match with a locked question shows the locked forecasts, with the lead picked by the selector where its pre-registered test was met. Otherwise, for tomorrow and a tracked entity, the browser computes the estimate from the published distribution, if the topic's gate is open, and shows the model, its record, the label "not a forecast of record, not part of the record, research project, not advice" and the nearest locked questions. Anything else is refused with the specific reason.

## What the pre-registered tests found (all free, all published)

- **Selector.** `select` did not significantly beat always-`ml` on locked questions (-0.0094 Brier, 95% interval [-0.0192, +0.0018], 371 questions): H-SEL1 not met, so locked questions still lead with `ml`. The blend beat the equal-weight mean (H-SEL2 met), and the selector was within the non-inferiority margin on thresholds and no worse calibrated (H-SEL3, H-SEL4 met).
- **Estimates.** Calibration was not good enough for crypto (ECE 0.123), currencies (0.100) and weather (0.138); the limit is 0.05. Power has no `dist` in old forecasts and is measured once forecasts carry it. With today's record the estimate feature is therefore open only for power, as "not yet measured".
- **Router.** The trained classifier did not beat the rules by a margin the interval could support (+0.103, interval [-0.073, +0.319]); no refusal was missed. The page routes with rules.

An honest "it does not help yet" is a valid result, and the page says so.

## Why it is built this way

- **Estimates are not forecasts.** A forecast of record exists before its answer and is locked; an estimate typed after the fact cannot be (I1). So it is labelled, computed in the browser, and never touches the ledger or a board (I4).
- **Selector from measured records, not confidence.** The closed `llm_router` escalated almost everything because a small model is never decisive. Here every choice rests on numbers in the pack.
- **Shrinkage.** A cell has few days; shrinking toward the domain mean stops one lucky week from deciding the lead.
- **Walk-forward with a lag.** Each day is answered from a fit on earlier, resolved days only (I3).
- **Hard guard.** A classifier is a probability; a refusal must be a rule.

## What was rejected

A server-side model answering any question (cost, abuse, invented facts); letting the classifier alone route (it did not beat the rules); showing every topic's estimate with a warning despite a failed calibration test; estimates beyond tomorrow without a per-lead backtest (proposed as T435, not built).

## Honest limits

The conservative estimate gate is my own reading of the pre-registered rule and the owner may override it. The router test set is synthetic and scored on an offline fixture pack. Crypto and currencies have no direction skill (centred at zero drift), and weather uses fixed error sds, which the replay found under-confident. The selector has few days per cell and falls back to `ml` often.

## Ten questions an interviewer may ask

1. **Why is an estimate not a forecast?** A forecast is locked before its answer exists. An estimate is computed on demand from a stored distribution and is not in the record.
2. **Why did you not open estimates for every topic after the owner allowed them?** The pre-registered replay rejected the calibration of three topics; the page must not show a probability the project's own test rejects.
3. **Why a trained selector and not a rule?** The owner asked for it; it also lets the data say when the answer is "just use `ml`", which is what it said.
4. **How do you avoid leakage in the selector?** It is refitted per batch day on questions at least two days old; a test plants a future outcome and checks it is never used.
5. **Why shrink the Brier?** Few days per cell; a raw mean overfits.
6. **Why did the classifier lose?** It beat the rules on point accuracy but the interval included zero, and the test set is small and synthetic. The rule was fixed in advance, so the page keeps the rules.
7. **Why can the classifier never undo a refusal?** A missed refusal on a finance question is the one error with real cost, so the guard is rules and wins.
8. **Why implement the Student-t tail in JavaScript?** No dependency and no server; the code is tested against SciPy at 20 points.
9. **Why are weather estimates uncalibrated?** The model uses a fixed error sd that is too wide for the realised errors; fitting it would be a new versioned model, not a live tweak (I8).
10. **What would you do next?** Re-run the replays on later data; weather waits for an archive of multi-day forecasts.
11. **How do multi-day estimates work, and why are they gated twice?** The one-step Student-t return distribution is widened by the square root of the lead (independent increments, nothing fitted). A backtest on one year of crypto prices and seven years of ECB fixings (`arena lab horizon`, pre-registered in `lab/prereg/horizon-r1.md`) checks the calibration per topic and lead (ECE at most 0.05). The page also requires that the topic's live next-day check is not `not met`, because the lead estimate is built on the same model. Today that second gate keeps crypto and currencies closed, which is the intended conservative outcome.
