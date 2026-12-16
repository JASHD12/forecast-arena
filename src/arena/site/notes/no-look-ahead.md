The easiest way to build a forecaster that looks brilliant is to let it see the answer. Nobody
does this on purpose. It happens when a feature is computed from a table that was later
revised, when a weather forecast issued at noon is used for a decision made at nine, or when an
AI agent searches the news and finds tomorrow's headline in a cached page. This note explains
the one rule that keeps the forecasters honest here, and how it is tested.

## The rule

A forecaster may only see data that was available at forecast time. Every value in the system
carries two times: when it describes (the hour of an electricity price) and when it could first
have been known (when the source published it). The second one is the one that matters.

## The design: one gateway

All forecaster data goes through one class, `AsOfStore` in `src/arena/domains/base.py`. It
stores each observation with its `available_at` time and answers one kind of question: what
was known about this series as of time T? Forecasters never call the data sources directly.
The classical model, the AI with data and the agent's tools all receive their inputs from the
same gateway, built for the same as-of time, so they compete on equal information.

This gives three properties.

- **Revisions cannot leak.** When a source corrects yesterday's value, the correction gets its
  own availability time. A forecast made before the correction keeps seeing the old value,
  exactly as it would have in real life.
- **Backtests replay the past honestly.** The one-year backtests run the same gateway with the
  clock set to each past morning. A backtest that is better than the live record is a warning
  sign, not a result.
- **Tools inherit the rule.** The agent's news search returns only items published before the
  forecast time, and its other tools read from the same store. A tool cannot become a side door.

## The tests

The gateway is tested where leakage usually hides: a value that becomes available one second
after the as-of time must not be returned; a revised value must not replace the original for
an earlier as-of time; a backtest feature computed for a day must be the same whether the later
data exists or not. Property-based tests in `tests/unit/test_properties.py` generate random
series and random as-of times and check that no returned row is from after the as-of time.

The ledger checks the other half. A forecast carries its creation time, and the verifier
compares it with the question's lock. On the record this site was built from, {forecasts}
forecasts were checked and {late} were written after their lock.

## Why not simpler

- **Train-test split by date.** Necessary but not enough: it guards the model's training rows,
  not the features computed for each forecast, and it says nothing about the AI forecasters,
  whose inputs are text.
- **Trust each forecaster to filter its own data.** That puts the rule in many places, and one
  forgotten filter is enough. One gateway puts it in one place with one set of tests.
- **Freeze a snapshot each morning and nothing else.** The morning snapshot exists and is stored
  on the ledger, but it does not help backtests, which need the same rule for every past day.

## What it costs

Every source adapter has to say when a value could first have been known, which most sources
do not publish: each adapter has a function with a conservative availability time (for example
the day-ahead prices count as known only after the auction's publication time), so a value
counts as available later than it probably was. That can only make a forecaster's information
older, never newer. The cost is a slightly weaker forecaster in exchange for a record that
cannot be accused of hindsight.

## Where to look

- `src/arena/domains/base.py`: `AsOfStore` and the domain contract.
- `src/arena/backtest/`: the backtests that replay the gateway day by day.
- `tests/unit/test_properties.py`: the invariants, tested on generated data.
