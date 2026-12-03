# Five stories in STAR form (T393)

Each story is true and comes from the repository: the decision records (`docs/project/DECISIONS.md`), the result files and the
generated [numbers.md](numbers.md), which holds every figure quoted here. Each ends with what I would do differently.

## 1. The AI did not win where I expected it to (weather)

**Situation.** The project asks when an LLM agent beats a classical model. I expected the agent to win somewhere numeric. **Task.** Find out
where, before the record could flatter me. **Action.** I pre-registered the comparison, scored every topic separately with day-block
intervals, and read the weather code to see why. The ML model turns the DWD forecast into a probability with a fixed error model; the language
models only get the same forecast as numbers and are told to start from the base rate. **Result.** On weather the ML model scores 0.0662
against 0.1229 for the AI agent and 0.1463 for the AI with data; on Wikipedia attention the agent is ahead of it (0.1041 against 0.1459, intervals overlapping). It is
too early to call, and I said so on the page. **Differently.** I would have given the agent an error-model tool from day one, and I would fit the
weather error model on stored forecast errors instead of fixed spreads (that is the next planned task, gated on 60 days of data).

## 2. A whole day's batch was lost, and the fix was to measure first

**Situation.** On 24 November the morning batch was never written: GitHub's scheduler had fired only about two of nine slots a day and the first
run on that day started at 09:52, after the 09:30 UTC lock. **Task.** Never write a forecast after its lock, and stop it happening again.
**Action.** The ledger refuses a late forecast (rule I1), so nothing was backdated; I recorded the miss, opened an incident, collected the
start times of the previous days, and raised the schedule from 9 to 42 slots while keeping runs idempotent. I also wrote down that the reliable fix
is an external trigger, which needs the owner's account. **Result.** The check that a morning batch exists now fails loudly, and the evidence is
in the decision record. **Differently.** I trusted a cron schedule to be on time; I would have measured its start times in the first week and
designed for the late case from the start.

## 3. The committee that answered 37 of 90 questions

**Situation.** I added a committee of specialist agents over the A2A protocol and pre-registered a test against one agent with skills.
**Task.** Run it once and report whatever happened. **Action.** The first run answered only 37 of 90 questions: the skeptic's reply failed to
parse because 119 of 316 calls ended at a 300-token output cap. My quorum rule recorded each as a skip with its reason instead of filling in a
number, which is how the cause became visible. I fixed it as a new version, `committee-r2`, pre-registered again, not by patching r1.
**Result.** Version r2 answered 87 of 90 questions and still did not beat one agent with skills (Brier difference +0.0060, interval
[-0.0036, +0.0152]) at about 1.4 times the cost. **Differently.** I should have run a ten-question dry run for format failures before spending on
the 90.

## 4. The fine-tune that beat its untuned self and still lost to the base rate

**Situation.** I fine-tuned a 1.5B open model (QLoRA) on replayed questions. **Task.** Decide, with numbers, whether it was worth running.
**Action.** Pre-registered the test on frozen questions it never saw, with the untuned model, the base rate and `ml` as references.
**Result.** It beat its untuned self (-0.0090 [-0.0148, -0.0028] on the October questions) and was worse than the base rate (+0.0145
[+0.0021, +0.0262]). The result is published with its card; the model is not in the headline. **Differently.** I would have checked the base rate
on the training questions before training, because a task this close to a coin flip has little for a small model to learn.

## 5. The token cap that the Status page showed wrongly

**Situation.** The daily token cap lived in three places: the code default, the workflows and the specification. **Task.** Make the Status page
tell the truth. **Action.** The page read the code default (400,000) while the workflows enforced 300,000, so it showed a share of the cap that was
too low. I aligned the default, then added a test that fails if the code default, the three workflows and the specification ever disagree.
**Result.** One number, enforced by a test. **Differently.** I would have written the consistency test when I introduced the second copy of the
number, not after it drifted.

## 6. The AI that was told to start from the classical model

**Situation.** The live agents were not beating the gradient-boosted model, and I wanted to know whether an LLM adds anything *on top of* it.
**Task.** Test that with a pre-registered rule and no new live risk. **Action.** I built `agent_analyst`: it starts from the `ml` forecast and may
change it only for evidence the model cannot see; I evaluated it on 90 November electricity questions replayed through the real model, against the
replayed `ml`, with the rule written first. **Result.** It beat the replayed `ml` (-0.0095 [-0.0168, -0.0025], interval entirely below zero), and on a
replay of Wikipedia attention questions it did too (see numbers.md, Tier C); on crypto it did not (interval includes zero), and on currencies no
arm beat the base rate (Tier D). These are replays on one model and one regime, not the live record, so they launched nothing by themselves; the live
comparison after 30 official days decides. **Differently.** I would have pre-registered the topics together from the start instead of running
electricity first, because the answer depends on the topic and a single-topic result invites over-reading.


## 7. The memory that the agent never used

**Situation.** I wanted an agent with a memory of its own track record, to show agent engineering beyond prompts and tools, without risking leakage.
**Task.** Build it so a gain could be credited to the memory and nowhere else. **Action.** I built `agent_memory`: `agent_skills` plus a `recall_memory`
tool that returns a calibration card of its own earlier forecasts and the closest earlier cases. The memory is written by code, not by a model, so it
cannot hold hindsight, and a recall returns only cases whose answer arrived before the forecast time (a unit test plants a future case). I
pre-registered four rules, one of them an attribution rule: the tool had to be used on at least half of the questions, or no gain would count. A first
paid run was cut off when the provider's own usage limit was reached; I recorded it as a non-result, wrote down that it would be repeated unchanged, and
repeated it after the limit was reset. **Result.** The memory did not beat `agent_skills` (+0.0029 [-0.0037, +0.0092], 330 questions, the rule needed the
whole interval below zero). The agent called the tool on 3 of 330 questions, so the attribution rule failed and nothing is credited to the memory; it
mostly compared `agent_skills` with itself. **Differently.** I would test the tool call itself first (does the model call a tool it is only offered?)
before spending on the comparison, and try putting the calibration card directly in the prompt as a new pre-registered version.

## 8. Serving an open model with vLLM, and the benchmark that failed three ways first

**Situation.** The live open models run on llama.cpp on a CPU runner, one question at a time, and I wanted to know whether a production-style inference server (vLLM) would serve them better.
**Task.** Answer that without a GPU, without spend and without touching the live record. **Action.** I wrote the benchmark and its rules before running it: the same
prompts and questions on both setups, vLLM at 1, 4 and 16 concurrent requests, four hypotheses. The first two runs failed before measuring anything (the
documented wheel URL returned 404, then the server binary was not on the PATH); I fixed each, recorded it, and capped myself at three attempts. **Result.**
The third run met three of the four rules: at 16 concurrent requests vLLM answered several times more requests per second than the live setup, both answered
every question, and its answers were not worse; the cold-start rule was missed by a hair. At one request at a time it was about even, so the gain comes
from batching, which the live job does not do. Nothing changed live. **Differently.** I would run the cheap checks (install, start, one request) in a
five-minute smoke job before the 40-minute benchmark, so the setup failures cost minutes instead of attempts.
