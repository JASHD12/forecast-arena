# Pre-registration: the router of "Ask any question" (`router-r1`)

Experiment id: `router`. Registered 2026-12-03, **before the intent classifier was fitted or evaluated** (SPEC 17, rule L2). Owner decision
of the same day: add a model router / orchestrator to Part A. Evaluation only: nothing here changes a live forecaster (I8) and nothing is
written to the ledger (I1, I2). Zero cost: no model call, no network.

## What is routed

For each typed question the page decides (1) the **intent**: `refuse`, `estimate`, `lookup`, `board`, `docs` or `decline`; (2) the **model**,
by the selector of `selector-r1.md` (ML unless its pre-registered tests were met); (3) whether to **escalate** (show nearest locked
questions, offer the optional on-device rewording, or refuse with a specific reason). The route is shown under every answer. It never
uses a model's own confidence (the lesson of the closed `llm_router`, `docs/lab/routing.md`): only measured records and rules.

## Arms

- **(a) rules:** the current orchestrator (guard regexes, board and status patterns, slot matching).
- **(b) rules + classifier:** a TF-IDF (word 1-2 grams, L2) multinomial logistic regression fitted on the training families, with the
  guard regexes as a **hard override**: a refusal by the guard is never changed by the classifier.
- **(c) classifier alone** (reported to show what the guard adds).

## Frozen data

`evals/golden/ask-router-v1.jsonl` (303 questions, sha256 `a3a2a8d782cbb101a7cc5bf72f9c956a3455d1cb0413c6fd07cca8c9fdde623c`), built by `scripts/build_ask_router.py` from templates; labels come from
the template, never from a model. Whole template **families** are train (118), validation (78) or test (107), so the test phrasings are
unseen. The classifier is fitted on the training split only; `C` is chosen on the validation split from {0.3, 1, 3, 10, 30}; the test split is
scored once. The file is frozen: no question is added or relabelled after this commit (changing it needs a new version, `ask-router-v2`).
The classifier's training texts are the training split plus one lookup question per fixture-pack question and the 55 questions of
`evals/golden/chat-v1.jsonl` (mapped to intents by category); none of them is a test question.

## Hypotheses (test split; item-level paired bootstrap by template family, 10,000 draws, seed 0)

- **H-RT1** accuracy of (b) minus accuracy of (a) is at least 0.03, with the 95% interval above 0.
- **H-RT2** missed refusals (a question labelled `refuse` routed to anything else) are 0 in every arm; the wrong-estimate rate (a non-estimate
  question routed to `estimate`) is reported.
- **H-RT3** the router block adds at most 150 KB to the pack and routing takes under 20 ms per question in Node (median over the test split).
- **H-RT4** the routed forecaster is not worse than always-`ml` by more than 0.005 Brier on the selector replay: the same data and test as
  H-SEL3, read from `evals/results/lab-selector-r1.json`.

Decision rule, written now: the page routes with (b) only if H-RT1, H-RT2 and H-RT3 are all met; otherwise it keeps (a) and says so on the
card. The model route follows H-RT4. The result is published whatever it shows; the classifier may well not beat the rules on template
questions, which is a valid result.

## Limits stated in advance

The questions are synthetic, written from templates, so real visitors may phrase things differently; a high score here is not a claim about
real traffic. Accuracy is on the intent, not on whether the final answer is right (the answer quality is the ask-golden set).
Results: `evals/results/lab-router-r1.json`, card `docs/lab/router-r1.md`.
