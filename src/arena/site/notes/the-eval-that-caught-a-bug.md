The first time I ran the evaluation harness on the AI forecasters, the scores were not the
interesting part. The interesting part was one boring metric: how often the model's first
answer was valid JSON. It was {before}, and the scores alone had not looked wrong. This note is
about why that number existed at all, what it found, and the second bug it found in itself.

## Why an evaluation apart from live

The live record answers the research question, but slowly: a difference between two
forecasters needs weeks of days (see the note on how many days it takes). It is also the one
thing that must never be tuned on, because changing a prompt after seeing how live questions
resolved would make the record meaningless. So the AI forecasters get a second, separate test
bench: `arena eval run` replays a frozen golden set of past electricity questions
(`{golden}`, pinned by its hash) through the same forecaster code, with the same prompts and
caps, and writes a result file labelled evaluation. Evaluation results never enter live scores
and are shown on their own page.

Each run records more than a score: Brier and log score, calibration, how many answers were
valid on the first try, how many needed the repair step, the stop reason of every call, tokens
and cost. The point of recording the dull metrics is that a model can produce reasonable
probabilities through a broken path, and a score alone will not tell you.

## What it found

The first runs showed a low first-try JSON rate, and the stop reasons said why: in the oldest
run, {max_tokens} calls ended with `max_tokens`. The output cap per call was too small for the
model's answer, so the JSON was cut off half-way. The repair step then rescued many of those
answers, so a probability still came out, just through the fallback path, with an extra call
and extra cost each time. A score alone would not have shown it.

The fix was a configuration change, a larger output cap per call, recorded as a new forecaster
version so the change is visible on the site and never mixed into one score. After it, the
same golden set gave a first-try JSON rate of {after}. The evaluation history now holds
{runs} comparable runs, each one a file in `evals/results/`.

## The second bug: in the metric

While checking the numbers, I found that the metric itself counted calls that had failed with
a provider error as valid JSON. A broken metric is worse than none: a run where every call
failed would have shown a perfect score. The fix leaves provider errors and budget stops out of
the share, because they say nothing about JSON validity, so a run where every call failed shows
no value instead of a perfect score. The unit test `test_json_validity_ignores_provider_errors` pins it.

## What I took from it

- **Measure the path, not only the outcome.** A forecast that arrives through a repair step
  costs more and fails differently. The repairs and errors per day are on the LLM
  observability page for the live forecasters too.
- **Freeze the test set.** The golden set is pinned by its hash, so two runs are comparable and
  nobody can improve a score by quietly changing the questions.
- **Version every change.** The prompt and the caps are part of the forecaster's version
  string, so a fix shows up as a new version with its own record.
- **Test the metric.** The evaluation code has its own unit tests, including the error case.

## What it does not show

The golden set is small and covers one topic, so it can show a broken path or a large change,
not a small improvement in skill. That is deliberate: it is a smoke test for the machinery, and
the live record, with its pre-registered read-out, is where skill is measured.

## Where to look

- `src/arena/evals/run.py`: the harness and its metrics.
- `evals/results/`: every run as a file, with versions and caps.
- The LLM evals page on this site: the runs side by side.
