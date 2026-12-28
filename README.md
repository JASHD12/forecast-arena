# Forecast Arena

**A live benchmark where an AI agent and a classical ML model forecast tomorrow, and every forecast is locked before the answer exists.**

[![CI](https://github.com/JASHD12/forecast-arena/actions/workflows/ci.yml/badge.svg)](https://github.com/JASHD12/forecast-arena/actions/workflows/ci.yml)  [![Live site](https://img.shields.io/badge/live-site-2f55d4)](https://jashd12.github.io/forecast-arena/)  [![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJASHD12%2Fforecast-arena%2Fmain%2Fdocs%2Fbadges%2Fcoverage.json)](.github/workflows/ci.yml)  [![Tests](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJASHD12%2Fforecast-arena%2Fmain%2Fdocs%2Fbadges%2Ftests.json)](tests)

[![Standings of the four headline forecasters](https://jashd12.github.io/forecast-arena/standings.svg)](https://jashd12.github.io/forecast-arena/leaderboard.html)

*The live official record, rebuilt daily: Brier score (lower is better) with 95% intervals. Research project, not advice.*

**Try it live:** the [site](https://jashd12.github.io/forecast-arena/), or the record on Hugging Face: a [dataset](https://huggingface.co/datasets/Jash700/forecast-arena) (Parquet, rebuilt from the ledger) and a [Space](https://huggingface.co/spaces/Jash700/forecast-arena) with read-only SQL and five MCP tools for AI clients.

**Use it in your browser:** [play today's round against the AI](https://jashd12.github.io/forecast-arena/play.html), [try to cheat the record](https://jashd12.github.io/forecast-arena/guide.html#cheat), [watch an agent work](https://jashd12.github.io/forecast-arena/llm-engineering.html#l-run) or [see what breaks first as the load grows](https://jashd12.github.io/forecast-arena/case-study.html#cs-load).

<!-- answer:start -->
**The answer so far:** in the first 30 official days the data cannot tell the LLM agent and the classical model apart (Brier difference +0.0063 [-0.0079, +0.0208] on 420 questions; negative favours the agent). The classical model beats the base rate (-0.0825 [-0.1071, -0.0597]). The rules were fixed in advance ([pre-registration](lab/prereg/live-readout-r1.md), [result with every topic](docs/report/forecast-arena-report.md#results)). The second read-out is at 60 official days (2027-01-22 or later).
<!-- answer:end -->

## The problem

Most forecasting claims cannot be checked. Three things go wrong:

- **Leakage:** the model saw data from after the forecast time.
- **Cherry-picking:** the comparison uses only the questions or days where one model looks good.
- **Hidden cost:** an LLM result is reported without what it cost per answer.

Forecast Arena removes all three. Every morning about 25 yes/no questions about tomorrow
(German electricity prices, weather, Wikipedia attention, exchange rates, crypto) get a
probability from simple baselines, a gradient-boosted model and several LLM forecasters,
**before the answer exists**. Each forecast is written to a public, hash-chained ledger;
when the data arrives, every forecast is scored on the same questions.

## How it works

```mermaid
flowchart LR
  subgraph Sources
    S1[SMARD power prices]
    S2[DWD weather via Bright Sky]
    S3[Wikimedia pageviews]
    S4[ECB reference rates]
    S5[CoinGecko crypto prices]
    S6[GDELT news tone]
  end
  subgraph "GitHub Actions (code from the stable branch)"
    E[Evening job: next day's questions]
    M[Morning job: forecasts + seal]
    R[Resolve job: outcomes + seals + site]
    T[Weekly job: retrain + reports]
  end
  L[(ledger branch: append-only JSONL + hash chain)]
  P[GitHub Pages: static site]
  Sources --> E --> L
  Sources --> M --> L
  Sources --> R --> L
  L --> R --> P
  L --> T --> L
  L -. hf-publish .-> HF[Hugging Face: dataset + Space]
  L -. baked copy .-> SH[AWS shadow runner: replays ml]
  AP[Ask API: Lambda + Bedrock + kill switch] -. reads published record .- P
```

Four design decisions carry the project (all twelve are in [`docs/adr/`](docs/adr/README.md)):

1. **Forecast before truth:** a forecast written after its 09:30 UTC lock is never stored ([ADR 0002](docs/adr/0002-forecast-before-truth.md)).
2. **One data path with an as-of time:** forecasters read data only through `AsOfStore`, which returns nothing published later ([ADR 0003](docs/adr/0003-as-of-gateway.md)).
3. **A public, append-only ledger:** a git branch whose days are sealed in a hash chain anyone can recompute ([ADR 0001](docs/adr/0001-ledger-on-a-git-branch-with-a-hash-chain.md)).
4. **Fair comparison:** the same questions for every forecaster, intervals that resample whole days, and a pre-registered read-out ([ADR 0004](docs/adr/0004-common-set-and-day-block-bootstrap.md), [ADR 0011](docs/adr/0011-pre-registration.md)).

## Results

<!-- resultstable:start -->
| Result | Number | Kind |
|---|---|---|
| Live record, official since 2026-11-23 | agent vs classical model, 30 days: Brier difference +0.0063 [-0.0079, +0.0208], no difference shown | [live leaderboard](https://jashd12.github.io/forecast-arena/leaderboard.html) |
| Gradient-boosted model vs base rate, German electricity | Brier 0.1930 vs 0.2466; difference -0.0536 [-0.0655, -0.0414], supported | backtest, 365 days ([card](docs/models/power.md)) |
| Home battery scheduled on the forecast | 481 EUR a year [444.3, 514.8], 93.2% of perfect foresight | backtest, 348 days ([card](docs/lab/decision-value-r1.md)) |
| Committee of agents vs one agent with skills (negative) | Brier difference +0.006 [-0.004, +0.015], no gain at higher cost | evaluation, 87 questions ([card](docs/lab/agent-committee-r2.md)) |
<!-- resultstable:end -->

All results, the lab table (about 50 experiments, many negative) and every backtest: [`docs/lab/README.md`](docs/lab/README.md).

[![The home page](docs/img/home.png)](https://jashd12.github.io/forecast-arena/)

*Screenshot of the site built from the public ledger on 2026-12-17. Research project, not advice.*

The site is static HTML built from the ledger: light and dark themes, self-hosted fonts
(Plus Jakarta Sans, DM Sans), no third-party requests and no cookies, and every page checked
for accessibility (WCAG AA) by `make a11y`.

## Run it

Python 3.12 or newer, `git` and `make`. No network and no API keys are needed for the checks.

```bash
git clone https://github.com/JASHD12/forecast-arena.git && cd forecast-arena
```

```bash
make setup
```

```bash
make check
```

```bash
make demo
```

`make check` runs lint, types, the unit tests and an offline end-to-end run of five simulated
days through the real job code. `make demo` builds the site from that run and serves it on
<http://localhost:8000>. To verify the public record yourself:

```bash
git clone --branch ledger --single-branch https://github.com/JASHD12/forecast-arena.git _ledger && .venv/bin/arena --ledger-dir _ledger ledger verify --git
```

To audit a forecaster's decisions on the record (alert costs, missed days included) with the
standard-library tool in [`examples/forecast-audit/`](examples/forecast-audit/README.md), turn the
Hugging Face copy into its input first:

```bash
.venv/bin/arena hub audit-input --data hf://datasets/Jash700/forecast-arena/data/ --forecasters ml,base_rate --out audit-input
```

More (Docker, the REST API, MCP and A2A access): [`docs/USAGE.md`](docs/USAGE.md).

## The code

| Folder | What it is | Open first |
|---|---|---|
| [`src/arena/ledger/`](src/arena/ledger/) | append-only store, day seals, verification | [`store.py`](src/arena/ledger/store.py) |
| [`src/arena/domains/`](src/arena/domains/) | question templates and the as-of data path | [`base.py`](src/arena/domains/base.py) |
| [`src/arena/forecasters/`](src/arena/forecasters/) | baselines, ML, LLM forecasters, registry | [`registry.py`](src/arena/forecasters/registry.py) |
| [`src/arena/agent/`](src/arena/agent/), [`src/arena/llm/`](src/arena/llm/) | tool-using agents, LLM adapters, cost caps | [`budget.py`](src/arena/llm/budget.py) |
| [`src/arena/scoring/`](src/arena/scoring/) | Brier and log scores, boards, intervals | [`stats.py`](src/arena/scoring/stats.py) |
| [`src/arena/ops/`](src/arena/ops/) | the scheduled jobs (evening, morning, resolve, weekly) | [`jobs.py`](src/arena/ops/jobs.py) |
| [`src/arena/site/`](src/arena/site/) | the static site built from the ledger | [`build.py`](src/arena/site/build.py) |
| [`src/arena/hub/`](src/arena/hub/) | the Hugging Face dataset, its cards and the audit adapter | [`dataset.py`](src/arena/hub/dataset.py) |
| [`src/arena/lab/`](src/arena/lab/) | pre-registered offline experiments | [`results.py`](src/arena/lab/results.py) |
| [`apps/`](apps/) | deployables: the Hugging Face Space, the Ask API Lambda and others | [`hf_space/app.py`](apps/hf_space/app.py) |
| [`.github/workflows/`](.github/workflows/) | CI, scheduled jobs, promotion to `stable` | [`promote.yml`](.github/workflows/promote.yml) |

**Read these five files first:** [`ledger/store.py`](src/arena/ledger/store.py),
[`ledger/verify.py`](src/arena/ledger/verify.py), [`scoring/stats.py`](src/arena/scoring/stats.py),
[`domains/base.py`](src/arena/domains/base.py) (`AsOfStore`, the as-of gateway) and
[`llm/budget.py`](src/arena/llm/budget.py). A guided tour: [`docs/CODE_TOUR.md`](docs/CODE_TOUR.md);
the design document: [`docs/DESIGN.md`](docs/DESIGN.md).

<!-- glance:start -->
**At a glance:** 1800+ passing tests, 87% coverage · 36 workflows · 51 lab evaluations · 29 explainers · 12 decision records · official record since 2026-11-23
<!-- glance:end -->

<!-- engineering:start -->
**Engineering in numbers:** 55,358 lines of Python in 338 modules · 1,764 test functions (1800+ passing), 87% coverage · strict mypy on the whole package · ruff rule families B, BLE, C4, C90, DTZ, E, F, I, PERF, PIE, PLR, PT, PTH, RET, RUF, S, SIM, T20, UP, W · 63 functions over 60 lines, the longest 217 · 55 named size-limit exceptions, a list that can only shrink · measured by [`scripts/quality_report.py`](scripts/quality_report.py)
<!-- engineering:end -->

## Limits and what I would do next

- Thirty official days are few: most comparisons per topic show no difference yet
  ([read-out](docs/report/forecast-arena-report.md#results)).
- Git timestamps are evidence, not cryptographic proof of time; a trusted timestamping
  service would close that gap.
- Backtests replay past days through today's code; forecasts that were never archived
  cannot be backtested. The full list is in [`docs/METHODS.md`](docs/METHODS.md#known-limitations).
- Next: the day-60 read-out, then a human forecasting panel on the same questions.

## How this was built

<!-- built:start -->
**How this was built:** I wrote the specification and the rules, made the decisions and merged 119 pull requests; AI coding agents wrote the code (730 commits) under 8 integrity rules that tests and CI enforce. [The full account](docs/HOW_THIS_WAS_BUILT.md).
<!-- built:end -->

<!-- contact:start -->
**Contact and facts:** English C1 (IELTS), German A1 (learning), Hindi (native) · [jashdeep188@gmail.com](mailto:jashdeep188@gmail.com)
<!-- contact:end -->

**For recruiters:** [About me](https://jashd12.github.io/forecast-arena/recruiters.html) · [technical report](docs/report/forecast-arena-report.md) ·
[one-page case study (PDF)](docs/case-study.pdf) · [all documentation](docs/README.md) ·
[auf Deutsch](docs/README.de.md)

Data: Bundesnetzagentur | SMARD.de, Deutscher Wetterdienst via Bright Sky (CC BY 4.0),
Wikimedia, the European Central Bank, GDELT and CoinGecko; details in [`docs/DATA.md`](docs/DATA.md).
Code: MIT ([`LICENSE`](LICENSE)). Security: [`SECURITY.md`](SECURITY.md). Changes: [`CHANGELOG.md`](CHANGELOG.md).
