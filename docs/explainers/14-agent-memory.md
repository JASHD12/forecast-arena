# 14 · Agent memory: an agent that remembers its own track record

## What it is
`agent_memory` is `agent_skills` plus one tool, `recall_memory`. When it forecasts a question it can ask once: *how did my earlier forecasts of this kind of question compare with how they resolved, and what happened in the closest earlier cases?* The answer is a small calibration card (my mean forecast, the YES rate, my Brier score against always forecasting the YES rate) and up to a few earlier cases with their outcomes. It is experimental, off by default, and not part of the headline board.

## How it works
- **The memory is built by code, not by a model.** `arena.memory.store.TrackRecordMemory` holds one case per resolved question (kind, text, outcome, my own probability if I gave one). Rebuilding it from the ledger gives the same fingerprint. Because no language model writes it, it cannot contain hindsight prose such as "that one was obviously going to go up".
- **No leakage.** A recall returns only cases whose answer arrived strictly before the forecast time, never the question being forecast. A unit test plants a case that resolves later and checks it is not returned.
- **Frozen and versioned.** The constants (a card reads a pattern only from at least 8 earlier forecasts, a 0.05 margin, text cut to 140 characters) and the prompt (`agent_system_v9`) are part of the version `memory-r1`; a change needs a new version.
- **Outside the research budget.** One recall per question, not counted against the four research tool calls, like loading a skill.
- **Walk-forward evaluation.** In the replay the harness processes questions in time order; the memory starts with outcomes of golden questions outside the sample and gains each scored question with the agent's own answer once that answer would have arrived. The pre-registration (`lab/prereg/agent-memory-r1.md`) fixed the hypotheses before any model call.

## Why this design
Memory is easy to claim and hard to test. The risks are leakage (using outcomes that had not arrived), hindsight prose in an LLM-written memory, and crediting a gain to memory when the agent never used it. The design answers each: an as-of filter with a test, a memory written by code, and an attribution rule (H-M3: the tool must be used on at least half of the questions after the first ten days).

## What was rejected
- **LLM-written reflections** (Reflexion-style lessons after each resolution): a paid call per resolved question, and lessons can encode hindsight. Possible as `memory-r2` after r1 is read.
- **A vector store of memories:** `similar_past_questions` already retrieves similar resolved questions; the memory here is small and structured.
- **Memory shared between forecasters:** it would mix records; each forecaster remembers only itself.

## The ten questions an interviewer is most likely to ask
1. **What is "memory" here, concretely?** A table of resolved questions with the agent's own earlier probability and the outcome, summarised by code into a calibration card and the closest cases.
2. **Why not let an LLM write the lessons?** Cost, and hindsight: a lesson written after the outcome can leak it into later questions. Code-written summaries cannot.
3. **How do you prevent leakage?** Only cases that resolved before the forecast time are returned, never the question itself; tested with a planted future case, and the replay is walk-forward.
4. **Does it break the rule against tuning on the live record?** No: the algorithm and prompt are frozen under a version. The memory's content grows, as a retrieval index or the learned blend does, but nothing is changed because of how one question resolved.
5. **How do you know the agent used it?** The result row counts successful recalls; H-M3 requires at least 50% use after the first ten days, and a gain is credited to the memory only then.
6. **What is the hypothesis and what would count as a win?** H-M1: lower Brier than `agent_skills` with a 95% day-block interval entirely below zero; H-M2 the same against `agent`. Anything else is reported as not met.
7. **What happens in the first days, when memory is empty?** By design the card says "too few earlier forecasts" and the agent behaves like `agent_skills`; results are pooled and per topic so this is visible.
8. **What does it cost?** One extra tool turn; the rule allows at most 1.4 times `agent_skills` per question. The run is about US$1 against the lab limit.
9. **What if it does not help?** It stays off and the card says so; a null result is a result, like the vision and calculator agents.
10. **What would you do next?** Read the result, then decide on `memory-r2` (LLM-written notes, evaluated the same way) or retire the idea; either way the live comparison on the 30th official day is the judge.
