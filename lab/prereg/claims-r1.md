# Pre-registration: are the factual claims in stored rationales true? (claims-r1)

Experiment id: `claims-r1`. Registered 2026-12-05, **before the checker was run on the live ledger**. Evaluation only (SPEC 17); no model call, no cost; nothing
changes a live forecaster (I4, I8). Idea from the OpenAI Cookbook examples on evidence-grounded review (AML analysis, prior-authorisation review; index read
2026-12-05, pages read before anything beyond the idea is taken). It goes one step further than `lab-grounding` (is a number in the prompt?): is the claim *true*?

## What is checked (frozen as `claims-r1`, electricity only)

A **claim** is a clause of a rationale or key factor of a stored forecast that contains exactly one calendar date (`15 Nov`, `Nov 15`; the year is the batch year),
exactly one non-trivial number (not a small integer below 10, not part of the date) and one metric word: `evening` (evening), `spread`, `min`/`minimum`/`low`,
`max`/`maximum`/`peak`/`hit`/`reached`, `mean`/`average` (checked in this order; the first that occurs wins). Clauses are split at `.`, `;`, `,` and ` and `.
The claim is compared with the `daily` table of the stored morning context of that question (the data the forecaster saw): **supported** if the day exists and its
value for the metric equals the number within max(0.5, 0.5% of the value); **contradicted** if the day exists and it does not; **unverifiable** if the day or the
metric is not in the context. Other domains are not parsed in r1 (their claims are not counted at all, not counted as unverifiable).

## Reported (computed by code from the ledger)

Per forecaster: claims found, supported, contradicted, unverifiable, the contradiction rate among checkable claims, and the mean Brier of forecasts that contain at
least one contradicted claim against those with none (descriptive, with both n; no inference is claimed below 30 forecasts in the smaller group).

## Parser precision (the human gate)

A parser can misread a sentence ("evening mean 254.62" against a table's evening value). Until the owner has labelled a seeded sample of 30 claims
(`arena lab claims --sheet`), the precision of the checker is reported as **unknown** and every rate above is a rate of what the checker flagged, not of what is wrong.

## Hypotheses (descriptive)

- **H-CL1:** the contradiction rate among checkable claims of every forecaster is reported with its n; no threshold is claimed.
- **H-CL2:** forecasts with a contradicted claim have a higher mean Brier than those without (direction only, with n).

## Limits

Electricity only; dates written as weekdays ("last Sunday") are not parsed; the checker does not read numbers it cannot place on a date; a correct claim about a
different metric than the parser inferred counts as contradicted until labels show how often that happens.
