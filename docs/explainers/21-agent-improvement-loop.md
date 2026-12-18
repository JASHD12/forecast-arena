# 21 · The agent improvement loop (T497)

What this is: a way to let a model suggest a better system prompt for the `agent` forecaster, and a rule, fixed in advance, that
decides whether the suggestion is better. It is an evaluation (SPEC 17): it never changes the live agent (I8).

## How it works

1. **Traces.** The current agent answers 90 sampled October electricity questions. We keep, per question, the answer, the real outcome, the Brier error
   and the compact tool trace (names, arguments, ok flag).
2. **Feedback, by code.** Worst answers, confident misses (above 0.8 or below 0.2 and wrong), tool errors, parse failures, calibration bins. Tools that
   have no data in a replay (news, Wikipedia, retrieval) are counted separately as "unavailable in replay": they are not the agent's fault.
3. **Proposal.** A reviewer model reads the current prompt and the feedback and returns JSON with a diagnosis and a full replacement of `agent_system`.
   Code checks it: only that file, the answer-format paragraph and `{max_calls}` unchanged, length 70% to 130%. Model text is data and never runs.
4. **Gate.** The text becomes the next free `agent_system_vN.md` (never over an old file) and runs on the 90 November questions next to the current
   agent. Accept only if the paired day-block Brier difference is at most -0.005 with an upper bound below 0.005, parse rate is not more than 2 points
   lower and tokens per question at most 1.25 times. At most three tries; each sees why the last was rejected.
5. **Test once.** Only an accepted candidate meets the third set (weather and attention after 2026-11-15, 60 each). Same rule. "Confirmed" means it
   also transfers to another topic family. Result, card and handoff are published whatever they show.

## Why this way (and what was taken from the cookbook)

Taken: traces, feedback, diagnosis, handoff. Added: the candidate is actually re-run, a gate decides, a frozen test set, an iteration cap and a cost cap.
Rejected: the Agents SDK, HALO and Promptfoo (new dependencies for work our client, harness and statistics already do), and model-written evals
(forecasts have outcomes, so a model does not need to grade a model). The knowledge cutoff of the model (June 2026) is before every question (I3).

## Ten questions an interviewer may ask

1. *Why not let the model grade its own prompt?* It would grade the same data it was tuned on and can agree with itself; outcomes are ground truth.
2. *How do you avoid overfitting to the training questions?* Three sets disjoint by batch day; the gate is on a different set than the feedback, and the test set is touched once and only after an accept.
3. *You look at up to three candidates on the validation set. Is that a problem?* Yes, a validation pass is a selection; that is why the test set exists and why the gate is conservative.
4. *Why is the gate so strict for 90 questions?* They cannot resolve effects below about 0.02 Brier; accepting noise would be worse than missing a small gain. A null result is a result.
5. *Can the reviewer break the agent?* Only the system prompt text changes, the answer contract and `{max_calls}` are checked verbatim, parse failures count in the gate, and a bad candidate is just rejected.
6. *Is that prompt injection safe?* Traces carry tool names and arguments, not tool output text, and the reviewer's reply is validated JSON used as text only; nothing is executed.
7. *Does it change the live forecaster?* No. A winner would be a new flag-off forecaster with a new, visible version string, pre-registered before its first live day.
8. *What does it cost?* About US$0.76 worst case, hard stop US$0.95, from measured cost per question; tests and dry runs use a fake model.
9. *What does a negative result teach?* That a model-written prompt edit does not beat the current prompt under a fair rule; it is published the same.
10. *What would you do next?* The free local-model arm, a larger validation set, and running the loop on other prompt files, each as a new pre-registered round.
