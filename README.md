# Forecast Arena

<!-- banner:start -->
<a href="https://jashd12.github.io/forecast-arena/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/banner-dark.svg"><img src="docs/img/banner-light.svg" width="100%" alt="Can an AI agent beat a classical model? Every forecast is locked before the answer exists. 420 questions in 30 live days, 365 days of price backtests, 52 lab runs failures included."></picture></a>
<!-- banner:end -->

**A live benchmark where an AI agent and a classical ML model forecast tomorrow, and every forecast is locked before the answer exists.**

### [Live site](https://jashd12.github.io/forecast-arena/) · [Case study](https://jashd12.github.io/forecast-arena/case-study.html) · [Technical report](docs/report/forecast-arena-report.md) · [About me](https://jashd12.github.io/forecast-arena/recruiters.html)

[![CI](https://github.com/JASHD12/forecast-arena/actions/workflows/ci.yml/badge.svg)](https://github.com/JASHD12/forecast-arena/actions/workflows/ci.yml)  [![Live site](https://img.shields.io/badge/live-site-2f55d4)](https://jashd12.github.io/forecast-arena/)  [![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJASHD12%2Fforecast-arena%2Fmain%2Fdocs%2Fbadges%2Fcoverage.json)](.github/workflows/ci.yml)  [![Tests](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJASHD12%2Fforecast-arena%2Fmain%2Fdocs%2Fbadges%2Ftests.json)](tests)

<!-- answer:start -->
**The answer so far:** in the first 30 official days the data cannot tell the LLM agent and the classical model apart (Brier difference +0.0063 [-0.0079, +0.0208] on 420 questions; negative favours the agent). The classical model beats the base rate (-0.0825 [-0.1071, -0.0597]).

The rules were fixed before the read-out ([pre-registration](lab/prereg/live-readout-r1.md), [every topic](docs/report/forecast-arena-report.md#results)). Next read-out: 60 official days (2027-01-22 or later).
<!-- answer:end -->

[![Standings of the four headline forecasters](https://jashd12.github.io/forecast-arena/standings.svg)](https://jashd12.github.io/forecast-arena/leaderboard.html)

*The live official record, rebuilt daily: Brier score (lower is better) with 95% intervals. Research project, not advice.*

## How it works

```mermaid
flowchart LR
  A[Public data] --> B[Questions<br/>about tomorrow] --> C[Forecasts:<br/>baselines, ML, LLM agents] --> D[Lock at 09:30 UTC,<br/>hash-chained ledger] --> E[Answers, scores,<br/>public site]
```

Every day the system asks yes/no questions about electricity prices, weather, Wikipedia attention, exchange rates and crypto. It runs by itself on GitHub Actions. Three rules make the result checkable:

- **No late forecasts.** A forecast written after the lock is never stored, and anyone can recompute the hash chain ([why](docs/adr/0002-forecast-before-truth.md)).
- **No future data.** Forecasters read data through one gateway that returns nothing published after the forecast time ([why](docs/adr/0003-as-of-gateway.md)).
- **No cherry-picking.** Every forecaster is compared on the same questions, with intervals that resample whole days ([why](docs/adr/0004-common-set-and-day-block-bootstrap.md)).

## Results

Differences are Brier scores with 95% intervals; negative favours the first one named.

<!-- resultstable:start -->
| Question | Result | Evidence |
|---|---|---|
| Does the AI agent beat the classical model? | No difference shown after 30 days: +0.0063 [-0.0079, +0.0208] | [live record](https://jashd12.github.io/forecast-arena/leaderboard.html) |
| Does the classical model beat the base rate on electricity prices? | Yes: Brier 0.1930 vs 0.2466, difference -0.0536 [-0.0655, -0.0414] | backtest, 365 days ([card](docs/models/power.md)) |
| What is the price forecast worth to a home battery? | 481 EUR a year [444.3, 514.8], 93.2% of perfect foresight | backtest, 348 days ([card](docs/lab/decision-value-r1.md)) |
| Is a committee of agents better than one agent? | No gain shown: +0.006 [-0.004, +0.015], at higher cost | evaluation, 87 questions ([card](docs/lab/agent-committee-r2.md)) |
<!-- resultstable:end -->

[All experiments and backtests](docs/lab/README.md), also the ones that did not work.

## What to look at for your role

<!-- roles:start -->
| If you hire for | Look at | Number | Code |
|---|---|---|---|
| **[AI engineer](https://jashd12.github.io/forecast-arena/for-ai-engineer.html)** | An evaluation loop that catches regressions | valid JSON 17% → 100% (evaluation) | [`run.py`](src/arena/evals/run.py) |
| **[ML engineer](https://jashd12.github.io/forecast-arena/for-ml-engineer.html)** | Low-latency serving, measured under load | p95 3.33 ms with one client | [`serve_load.py`](scripts/serve_load.py) |
| **[Data scientist](https://jashd12.github.io/forecast-arena/for-data-scientist.html)** | A recommendation in money | 481 EUR a year (backtest) | [`value.py`](src/arena/decision/value.py) |
| **[Software engineer](https://jashd12.github.io/forecast-arena/for-software-engineer.html)** | Data that cannot be rewritten | 2,527 files verified in 1.24 s | [`store.py`](src/arena/ledger/store.py) |
<!-- roles:end -->

Reading the code? Start with the [code tour](docs/CODE_TOUR.md), then the [design document](docs/DESIGN.md) and the [decision records](docs/adr/README.md).

## Try it

[![The home page](docs/img/home.png)](https://jashd12.github.io/forecast-arena/)

*Screenshot of the site built from the public ledger on 2026-12-30. Research project, not advice.*

[Play a round against the AI](https://jashd12.github.io/forecast-arena/play.html) · [try to cheat the record](https://jashd12.github.io/forecast-arena/guide.html#cheat) · [watch an agent work](https://jashd12.github.io/forecast-arena/llm-engineering.html#l-run) · on Hugging Face: [dataset](https://huggingface.co/datasets/Jash700/forecast-arena) and [Space](https://huggingface.co/spaces/Jash700/forecast-arena)

## Run it

You need Python 3.12 or newer, `git` and `make`. The checks need no network and no API keys.

```bash
git clone https://github.com/JASHD12/forecast-arena.git && cd forecast-arena
```

```bash
make setup
```

`make check` runs lint, types, the unit tests and five simulated days through the real job code. `make demo` builds the site from that run and serves it on <http://localhost:8000>. To verify the public record yourself:

```bash
git clone --branch ledger --single-branch https://github.com/JASHD12/forecast-arena.git _ledger && .venv/bin/arena --ledger-dir _ledger ledger verify --git
```

More, including Docker, the REST API and MCP: [`docs/USAGE.md`](docs/USAGE.md).

## Limits

- Thirty official days are few, so most comparisons per topic show no difference yet.
- Git timestamps are evidence, not cryptographic proof of time.
- Backtests replay past days through today's code. [All known limits](docs/METHODS.md#known-limitations).

<!-- built:start -->
**How this was built:** I wrote the specification and the rules, made the decisions and merged 119 pull requests; AI coding agents wrote the code (730 commits) under 8 integrity rules that tests and CI enforce. [The full account](docs/HOW_THIS_WAS_BUILT.md).
<!-- built:end -->

<!-- contact:start -->
**Contact and facts:** English C1 (IELTS), German A1 (learning), Hindi (native) · [jashdeep188@gmail.com](mailto:jashdeep188@gmail.com)
<!-- contact:end -->

[Case study as PDF](docs/case-study.pdf) · [all documentation](docs/README.md) · [auf Deutsch](docs/README.de.md)

Data: Bundesnetzagentur | SMARD.de, Deutscher Wetterdienst via Bright Sky (CC BY 4.0),
Wikimedia, the European Central Bank, GDELT and CoinGecko; details in [`docs/DATA.md`](docs/DATA.md).
Code: MIT ([`LICENSE`](LICENSE)). Security: [`SECURITY.md`](SECURITY.md). Changes: [`CHANGELOG.md`](CHANGELOG.md).
