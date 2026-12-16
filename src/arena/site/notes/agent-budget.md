An AI agent with tools is the forecaster most likely to quietly spend too much: it decides how
many calls to make, its prompts grow with each tool result, and a provider error invites a
retry. This project runs unattended every morning on a fixed budget, so the budget is enforced
in code, and running out of it is a visible event on the site, never a silent guess.

## The caps

Three hard caps apply to every AI forecaster together, counted across all runs of a UTC day:
at most {requests} requests, at most {tokens} tokens (input plus output), and at most
{output} output tokens per call. The agent also has a limit of {tool_calls} tool calls per
question, enforced by the harness, not by the prompt, so a tool result that says "call me
again" cannot buy more calls. The caps are the same in the workflows and in the code defaults,
and the Status page shows the real numbers.

## Check before the call, not after

`BudgetGuard` in `src/arena/llm/budget.py` reads the usage already spent today from the day's
run manifests on the ledger, using the provider's own usage fields. Before each call it checks
that one more request fits and that the most this call could use fits under the token cap: an
estimate of the input from its length in characters (deliberately rough and on the high side,
{chars} characters per token) plus the full output cap. If the client is set to retry, each
attempt is counted in advance. A cap is never crossed by the call that checks it.

When a call fails after the provider may already have billed it and the usage is unknown, the
guard records a reservation of the estimated size instead of zero. Unknown usage is treated as
spent, so a run of errors cannot hide cost.

## A skip instead of a guess

When the next call would cross a cap, the guard raises `BudgetExhausted` and the forecaster
records a skip with the reason `budget_exhausted` for that question. It does not publish a coin flip,
the base rate or the classical model's number in its place. A forecaster that is short of
budget therefore has fewer forecasts, and every comparison on the site uses only the questions
both sides answered, so a skip can never flatter or punish a score. On the record this site was
built from, there are {budget_skips} budget skips among {skips} skips in total, each one listed
with its reason.

## What I rejected

- **Retry until it works.** Hides outages and multiplies cost. Retries are bounded and counted
  before the first attempt.
- **Fill the gap with a default probability.** Makes the record look complete and quietly
  helps weak forecasters on hard days.
- **A monthly budget.** Too coarse for a daily job: one bad morning could spend a month. A
  daily cap limits the damage to one day.
- **Trusting the prompt to limit tool use.** Text from tools is data; only the harness can
  enforce a limit.

## What it costs

A conservative estimate leaves some budget unused, and on a heavy day the last forecasters in
the run may skip. I accept that: the alternative is a record that is complete but not true. The
token cap has been changed by the owner several times, each change written into the
specification with its date and the measured daily use, never silently.

## Where to look

- `src/arena/llm/budget.py`: the caps, the check and the reservation.
- `src/arena/agent/`: the agent loop and its tool-call limit.
- The Status page: today's usage against the caps.
