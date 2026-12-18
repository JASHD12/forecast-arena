# Weekly plan: about 15 hours of your own work (T553)

A checklist, not a claim. Tick it in your own copy each week; adjust after four and eight weeks from
what the applications tracker (`docs/owner/applications.csv`) shows.

| Hours | What | Done when |
|---|---|---|
| 5 | Algorithms practice (arrays, hashing, two pointers, graphs, dynamic programming), timed, in Python | 10 to 12 problems a week, half of them medium or harder |
| 4 | Your own code: the core exercises in `exercises/core/` (one per week), then the feature below, then the upstream contribution (`docs/upstream/scores-candidate.md`) | the tests pass and the commit is under your name |
| 3 | ML system design out loud: one walk-through of `docs/interview/ml-system-design.md` per session, recorded on your phone, replayed once | you can draw it without notes |
| 3 | Applications and referrals (`docs/owner/referral-kit.md`) | ten referral requests and five tailored applications a week |

## Your own feature (D2): more server processes for the prediction API

The pre-registered load test missed its batching target, and throughput fell when clients were
added (`docs/lab/serve-load-r1.md`). The obvious next step is yours to build and measure, by hand:

1. Add a `--workers N` option to `scripts/serve_load.py` (uvicorn's `workers` setting; the app needs
   an import string such as a small factory module for that).
2. Write a pre-registration first (a new file `serve-load-r2.md` next to `lab/prereg/serve-load-r1.md`): the hypothesis, the cells (1, 2
   and 4 workers at 4 and 16 clients), the rule.
3. Run it, commit the result and the card, and say in the card whether it held.
4. Ask the agent for a review (`/code-review`); it reviews, it does not write it.

This gives you a story that is entirely yours: a measured problem, a hypothesis, a fix, a result.
