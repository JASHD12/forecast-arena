The question visitors ask first is the one this site answers last: so, does the AI beat the
classical model? The honest answer depends on a number most dashboards never show, the number
of days you need before a difference means anything. This note explains how that number is
computed here and why the answer is fixed in advance.

## Why questions are not independent

On one day the site asks many questions, and they share weather, market news and the same
morning data. If the model is off on a windy day, it tends to be off on several questions at
once. Treating every question as an independent sample would make intervals far too narrow
and a lucky week look like skill. So the unit of evidence is the day, not the question.

## The method

Every comparison is paired: two forecasters on exactly the same questions, the common set that
every forecaster of the headline group answered. For each day, the difference in their average
Brier score is one number. The interval around the mean difference comes from a day-block
bootstrap in `src/arena/scoring/stats.py`: whole days are resampled with a fixed seed, so the
correlation inside a day stays intact and the result is reproducible to the last digit.

A difference is called real only when the interval excludes zero. The read-out adds a
Diebold-Mariano test for each pair and corrects the p-values for the many pairs and topics with
the Holm method, which is stricter than the interval rule, never looser.

## How many days

The same daily differences give a planning number: how many days are needed to detect a gap of
0.01 or 0.02 in Brier score with 80% power at the 5% level, given how much the daily difference
varies. The Findings page shows it for each pair. On the record this site was built from:
{power}

These numbers decide nothing. They explain why a table of scores after a week is mostly noise,
and why the site says "too early to tell" instead of ranking forecasters by the third decimal.

## Fixed in advance

The analysis of the live record is pre-registered (`lab/prereg/live-readout-r1.md`): which
pairs are compared, on which questions, with which test, which words describe each outcome, and
when. It was registered part-way through the first window, while the running scores were already
public every day, so it does not make anyone blind to the data. What it fixes is the analysis,
so the result cannot be chosen after seeing it. The read-out happens at two fixed points, after
the first {r1} and the first {r2} official days; before a window is complete, the read-out code
returns `pending` and computes no score. The official record itself started by a rule, not by
choice: after five clean days in a row and not before a date fixed in advance. The record this
site was built from has {official_days} official days.

## What I rejected

- **Per-question tests.** Simple, and wrong for correlated questions.
- **Looking every day and stopping when it looks significant.** The classic way to find an
  effect that is not there. Fixed windows and a fixed test remove the temptation.
- **One headline number with no interval.** A score without its uncertainty invites the wrong
  conclusion, so every score on the site comes with an interval or a sample size.

## Where to look

- `src/arena/scoring/stats.py`: the bootstrap, the paired difference, the test and the
  days-needed calculation.
- `src/arena/analytics/readout.py`: the pre-registered read-out and the Holm step.
- The Findings page: the intervals and the planning numbers for the current record.
