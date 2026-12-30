# Using Forecast Arena

## Following the benchmark

You do not need to install anything to follow the benchmark.

| I want to... | Go to |
|---|---|
| See today's questions and every forecaster's probability | [Home](https://jashd12.github.io/forecast-arena/) and [Questions](https://jashd12.github.io/forecast-arena/questions/index.html) |
| See who is winning | [Leaderboard](https://jashd12.github.io/forecast-arena/leaderboard.html) (says "too early to tell" until there is enough data) |
| See whether a forecaster's 70% really means 70% | [Calibration](https://jashd12.github.io/forecast-arena/calibration.html) |
| Read the answer to the research question | [Findings](https://jashd12.github.io/forecast-arena/findings.html) |
| Check that the system ran today | [Status](https://jashd12.github.io/forecast-arena/status.html) |
| Understand the scoring in plain language | [Guide & FAQ](https://jashd12.github.io/forecast-arena/guide.html) |
| Read the full methods | [Methods](https://jashd12.github.io/forecast-arena/methods.html) |
| Get each day's questions in a feed reader | [Atom feed](https://jashd12.github.io/forecast-arena/feed.xml) |

How to read a question: each one is a yes/no statement about tomorrow with an exact
resolution rule (source, threshold, time zone). Every forecaster gives the probability of
YES before 09:30 UTC. When the official data is published, the question resolves and
each forecast gets a Brier score (0 is perfect, 0.25 is what always saying 50% earns,
lower is better).

**Check the record yourself.** Every question, forecast and outcome is an append-only
file on the [`ledger` branch](https://github.com/JASHD12/forecast-arena/tree/ledger),
sealed by a hash chain. After `make setup` (see "Reproduce it"), anyone can verify that
nothing was changed after the fact:

```bash
git clone --branch ledger --single-branch https://github.com/JASHD12/forecast-arena.git _ledger
```

```bash
.venv/bin/arena --ledger-dir _ledger ledger verify --git
```

**Forecast yourself.** A human panel that forecasts the same questions is planned; it
opens once the panel is set up (`docs/PANEL_SETUP.md`).

## Running it yourself

Requirements: Python 3.12 or newer, `git`, `make`. `uv` is optional (faster installs).

```bash
git clone https://github.com/JASHD12/forecast-arena.git
```

```bash
cd forecast-arena
```

```bash
make setup
```

```bash
make check
```

`make setup` creates `.venv` with the pinned dependencies from `requirements/lock.txt`.
`make check` runs the linter, the unit tests and an offline end-to-end run of five
simulated days through the real job code on recorded data. It needs no network and no
API keys.

Other entry points:

| Command | What it does |
|---|---|
| `make smoke-sources` | fetches the latest data from each live source (network) |
| `make site-e2e` | builds the site from the offline run into `_site_e2e/` |
| `make a11y` | accessibility lint of that site (needs Node.js and `npm ci` in `tools/a11y`) |
| `.venv/bin/arena --help` | the command-line interface (jobs, ledger, site, reports) |
| `.venv/bin/arena report backtest-power --first 2025-11-01 --last 2026-10-31` | power backtest (after `arena data backfill`) |

## Audit a forecaster

To audit a forecaster's decisions on the record (alert costs, missed days included) with the
standard-library tool in [`examples/forecast-audit/`](../examples/forecast-audit/README.md), turn the
Hugging Face copy into its input first:

```bash
.venv/bin/arena hub audit-input --data hf://datasets/Jash700/forecast-arena/data/ --forecasters ml,base_rate --out audit-input
```

## Quickstart with Docker

```bash
docker compose up --build
```

Then open <http://localhost:8000/docs> for the read-only REST API (it serves the offline
end-to-end ledger; the comment in `compose.yaml` shows how to serve the real record).

The same server also mounts `arena-oracle`, the benchmark as a read-only A2A agent, at `/a2a` (see below).

LLM forecasters only call a real provider inside GitHub Actions, with hard daily caps;
locally and in tests they use a scripted fake.

## Ask the benchmark from Claude (MCP)

`arena mcp` serves a local copy of the ledger to any MCP host over stdio, read-only, with
four tools: `list_questions`, `get_question`, `leaderboard` and `run_sql` (one SELECT
over the DuckDB tables of the Open data page; file and network access are switched off).

```bash
git clone --branch ledger --single-branch https://github.com/JASHD12/forecast-arena.git _ledger
```

```bash
.venv/bin/pip install -r requirements/mcp.txt
```

```bash
claude mcp add forecast-arena -- "$PWD/.venv/bin/arena" --ledger-dir "$PWD/_ledger" mcp
```

For Claude Desktop, add the same command and arguments as a server entry in its
`claude_desktop_config.json`. Then ask, for example, "Which forecaster has the best Brier
score on electricity questions?"

## Ask the benchmark from another agent (A2A)

MCP connects an agent to tools; the Agent2Agent (A2A) protocol connects an agent to another agent. `arena-oracle` is the benchmark as a read-only A2A agent (official `a2a-sdk`, Apache-2.0): it publishes an Agent Card, answers `list_questions`, `get_question`, `leaderboard` and `explain_method`, refuses advice, stock and personal-data questions, and writes nothing. It is mounted at `/a2a` by the REST API, so the Docker image and the Kubernetes demo serve it, and CI fetches its card and asks it a question. It is not hosted publicly (the site is static).

```bash
.venv/bin/pip install -r requirements/a2a.txt
```

```bash
.venv/bin/arena --ledger-dir _ledger a2a ask --text "who leads on electricity?"
```

The same A2A layer runs the experimental **committee** forecaster (`agent_committee`, off): a chair that calls four specialist agents in-process (`src/arena/a2a/`, `src/arena/agent/committee.py`, [explainer](../docs/explainers/11-multi-agent-a2a.md)). Its rules were pre-registered before any run ([`lab/prereg/agent-committee.md`](../lab/prereg/agent-committee.md)).

A pre-registered **crowd-mood experiment** tests whether the tone of GDELT news predicts crypto moves beyond `ml` (backtest only, off; [explainer](../docs/explainers/12-sentiment.md), [card](../docs/lab/sentiment.md), [pre-registration](../lab/prereg/sentiment.md)). No Reddit, no X, no stored text.
