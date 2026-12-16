# Forecast Arena

**A live benchmark where an AI agent and a classical ML model forecast tomorrow, and every forecast is locked before the answer exists.**

[![CI](https://github.com/JASHD12/forecast-arena/actions/workflows/ci.yml/badge.svg)](https://github.com/JASHD12/forecast-arena/actions/workflows/ci.yml)  [![Live site](https://img.shields.io/badge/live-site-3b3fc4)](https://jashd12.github.io/forecast-arena/)  [![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJASHD12%2Fforecast-arena%2Fmain%2Fdocs%2Fbadges%2Fcoverage.json)](.github/workflows/ci.yml)  [![Tests](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FJASHD12%2Fforecast-arena%2Fmain%2Fdocs%2Fbadges%2Ftests.json)](tests)

[![Standings of the four headline forecasters](https://jashd12.github.io/forecast-arena/standings.svg)](https://jashd12.github.io/forecast-arena/leaderboard.html)

<!-- topcaption:start -->
*Chart: the live official record since 2026-11-23, rebuilt daily with the site; Brier score, lower is better; bars are 95% intervals. The comparisons below are a snapshot of 2026-12-03 (114 official questions over 9 days; **too early to tell.**); research project, not advice.*
<!-- topcaption:end -->

<!-- top:start -->
- **What the forecast is worth in euros (backtest):** scheduling a home battery on the forecast of tomorrow's German day-ahead prices instead of on no price information would have saved 481 EUR a year [444.3, 514.8] on 348 test days, 93.2% of what perfect foresight saves, and +32 EUR against planning on yesterday's prices [23.8, 42.1]; for an electric car the saving is 60 EUR a year. Spot energy only, illustrative devices ([card](docs/lab/decision-value-r1.md), [try it](https://jashd12.github.io/forecast-arena/value.html)).
- **Where the ML model wins, and why:** on weather it scores Brier 0.066 against 0.123 for the AI agent and 0.146 for the AI with data (45 questions, rehearsal and official days together); on electricity 0.179 against 0.194. The ML model turns the DWD forecast into a probability with a fixed error model; the language models only read the same forecast as numbers. Too early to tell, but that is the pattern.
- **Where the AI agent wins:** on Wikipedia attention, a news-driven topic, the AI agent scores Brier 0.104, ahead of the ML model's 0.146 (45 questions; the intervals overlap).
- **One honest negative result:** a committee of specialist agents did not beat one agent with skills (Brier difference +0.0060 [-0.0036, +0.0152], 87 questions) and cost about 1.4 times as much per question; a QLoRA fine-tune of a 1.5B model was worse than the base rate (+0.0145 [+0.0021, +0.0262], 186 questions) ([committee](docs/lab/agent-committee-r2.md), [fine-tune](docs/lab/qlora-r1.md)); news tone from GDELT added no measurable gain to `ml` on crypto moves (+0.0035 [-0.0005, +0.0077], 1000 questions; backtest; [card](docs/lab/sentiment.md)).
<!-- top:end -->

**What I built:**
- **Data pipeline with an as-of gateway:** no forecaster can see data from after its forecast time ([`src/arena/sources/`](src/arena/sources/)).
- **Classical ML with champion/challenger promotion** and calibration ([`registry.py`](src/arena/forecasters/registry.py)).
- **LLM agents with tools, evals and hard cost caps** ([`src/arena/agent/`](src/arena/agent/), [`src/arena/evals/`](src/arena/evals/)).
- **A tamper-evident ledger:** append-only, hash-chained, verifiable by anyone ([`src/arena/ledger/`](src/arena/ledger/)).
- **Operations that fail loudly:** scheduled jobs, CI gates, health checks, incident issues ([architecture](docs/interview/system-design.md), [design doc](docs/DESIGN.md)).

<!-- built:start -->
**How this was built:** I wrote the specification and the rules, made the decisions and merged 102 pull requests; AI coding agents wrote the code (658 commits) under 8 integrity rules that tests and CI enforce. [The full account](docs/HOW_THIS_WAS_BUILT.md).
<!-- built:end -->

**For recruiters (60 s):** [the recruiter page](https://jashd12.github.io/forecast-arena/recruiters.html) · [live site](https://jashd12.github.io/forecast-arena/) · [technical report](docs/report/forecast-arena-report.md) · [one-page case study (PDF)](docs/case-study.pdf) · [model cards](docs/model-cards/README.md) · [code tour](docs/CODE_TOUR.md)
<!-- contact:start -->
**Contact and facts:** Open to relocating anywhere in Germany · English C1 (IELTS), German A1 (learning), Hindi (native) · [jashdeep188@gmail.com](mailto:jashdeep188@gmail.com)
<!-- contact:end -->

<!-- glance:start -->
**At a glance:** 500+ passing tests, 87% coverage · 36 workflows · 50 lab evaluations · 27 explainers · official record since 2026-11-23 (9 days, too early to tell)
<!-- glance:end -->

<details>
<summary><strong>More: what this is, results, experiments, how it works, how to run it</strong></summary>

**Can an LLM agent beat a classical ML model at forecasting tomorrow?** Forecast Arena is a
live, public benchmark: every day, baselines, a gradient-boosted model and several LLM
forecasters publish a probability for yes/no questions about tomorrow (electricity prices,
weather, Wikipedia attention, exchange rates, and from 23 November 2026 crypto prices) **before the answer exists**, into an
append-only, hash-chained ledger. When the data arrives, every forecast is scored.

| | |
|---|---|
| **Live since** | 13 November 2026, about 30 to 43 questions a day on five topics: electricity, weather, Wikipedia attention, exchange rates and, since 23 November 2026, crypto prices (forecasting exercise only, no trading, data from CoinGecko); crypto joins the overall boards after 30 days |
| **Status** | the **official record started on 23 November 2026** (five clean days in a row, then the owner's fixed start date); days before that are rehearsal and are shown but do not count towards headline scores |
| **Who forecasts** | base rate, persistence, a gradient-boosted ML model, Claude (with data, with tools, as a LangGraph agent; a question-only variant was retired on 2026-11-27), an open 1.5B model on CPU, and eight experimental variants that run live (agents with skills, hybrid retrieval, a committee, a reviewer of the ML forecast, a QLoRA-tuned model, a learned blend; four others were retired on 2026-11-30 for cost, their earlier forecasts stay), each outside the headline board with its status on the [Methods page](https://jashd12.github.io/forecast-arena/methods.html) |
| **Honest so far** | the ML model beats the baselines in backtest; whether an LLM agent beats it live is too early to tell; the fine-tuned model has no edge over its untuned base ([card](docs/lab/qlora-r1.md)); the skills, calculator and committee agents run live by the owner's decision although they missed their pre-registered rules ([lab page](https://jashd12.github.io/forecast-arena/lab.html)); an LLM that starts from the ML forecast beat it on a replay of electricity questions ([card](docs/lab/analyst-and-calibration.md)) |

<!-- headline:start -->
**Result so far (backtest, not the live record):** over 365 days of German day-ahead electricity, the gradient-boosted model scores Brier 0.1930 against 0.2205 for "same as last time" and 0.2466 for the base rate (lower is better; always saying 50% scores 0.25). Paired difference to persistence: -0.0275 [-0.0378, -0.0162], supported. Caveat: the 2190 questions come from only 365 independent days (about 6 correlated questions per day), so intervals resample whole days.

**Live record:** the first batch was 2026-11-13; days before 2026-11-23 are rehearsal and do not count towards the headline scores, and the official record has run since 2026-11-23 (`meta/official_start.json` on the ledger branch). Whether LLM agents beat the classical model is **too early to tell**; the [Status page](https://jashd12.github.io/forecast-arena/status.html) shows the current counts.
<!-- headline:end -->

**[Live site](https://jashd12.github.io/forecast-arena/)** ·
**[For recruiters: 60-second tour](https://jashd12.github.io/forecast-arena/recruiters.html)** ·
**[Status](https://jashd12.github.io/forecast-arena/status.html)** ·
**[Ask the Arena](https://jashd12.github.io/forecast-arena/ask.html)** ·
[Code tour](docs/CODE_TOUR.md) · [Architecture](#how-it-works) · [Reproduce it](#reproduce-it)

[![The home page](docs/img/home.png)](https://jashd12.github.io/forecast-arena/)

*Screenshot of the site built from the public ledger on 2026-12-04. Research project, not advice.*

## What I built, in detail

- **Data pipeline with an as-of gateway:** public sources only, and no forecaster can see data from after its forecast time ([`src/arena/sources/`](src/arena/sources/), [`src/arena/domains/`](src/arena/domains/)).
- **Classical ML with champion/challenger promotion:** gradient boosting, calibration and a weekly CI-gated promotion rule ([`registry.py`](src/arena/forecasters/registry.py), [`weekly.py`](src/arena/ops/weekly.py)).
- **LLM agents with tools, evals and cost caps:** tool-using, LangGraph and committee agents, golden-set evals, hard daily token caps ([`src/arena/agent/`](src/arena/agent/), [`src/arena/evals/`](src/arena/evals/)).
- **A tamper-evident ledger:** append-only and hash-chained on a git branch, so a forecast written after its question locked is detectable ([`src/arena/ledger/`](src/arena/ledger/)).
- **Cloud on AWS (Terraform, no stored keys, opt-in):** GitHub OIDC, an optional Lambda "Ask the Arena" API on Amazon Bedrock with a US$10 monthly cap and kill switch, a shadow runner that replays the `ml` forecaster from a baked ledger copy, a monthly retrain on Fargate Spot, our own open model served from a Lambda container, a Parquet data lake on Athena, a Step Functions state machine and a Cost Explorer report (all off by default); plan runs on every pull request, applying is a manual step by the owner ([`infra/aws/`](infra/aws/), [explainer](docs/explainers/18-aws-bedrock.md), [platform explainer](docs/explainers/20-aws-platform.md)).
- **LLM inference engineering:** a paged-KV, chunked-prefill and prefix-cache simulator, a serving harness over five engines (vLLM, SGLang, llama.cpp, TensorRT-LLM, LiteRT-LM) and a pre-registered benchmark whose runs are still pending ([`engine_sim.py`](src/arena/lab/engine_sim.py), [`serving_backends.py`](src/arena/llm/serving_backends.py), [prereg](lab/prereg/serving-r2.md), [explainer](docs/explainers/19-inference-engines.md)).
- **CI/CD and operations that fail loudly:** scheduled GitHub Actions with an install-free gate, a workflow-syntax test, idempotent jobs, Docker, Kubernetes (kind), health checks with incident issues ([`.github/workflows/`](.github/workflows/), [`gate_due.py`](scripts/gate_due.py), [`deploy/`](deploy/)).


## What this shows

<!-- highlights:start -->
- **A classical model that clearly beats the base rate** (backtest, 365 days of German electricity): Brier 0.1930 vs 0.2466, paired difference -0.0536 [-0.0655, -0.0414]. Calibrated gradient-boosted quantile regression.
- **Honest champion/challenger:** an Optuna-tuned LightGBM challenger improved Brier by -0.0045 [-0.0069, -0.0021] (supported); a PyTorch network (-0.0003 [-0.0087, +0.0081], interval includes zero), four time-series models (Chronos-2 0.2073, Chronos-Bolt 0.2142, SARIMAX 0.2279, ETS 0.2441) and a global LightGBM (+0.0149 [+0.0097, +0.0198], supported) did not beat the champion, and say so.
- **LLM engineering with evals:** a frozen golden set caught a silent output-cap truncation; first-try valid JSON went from 17% to 100%. Tool-using agent, LangGraph agent, RAG over past questions, tracing, hard daily cost caps.
- **Forecasts locked before the truth:** an append-only, hash-chained ledger on a git branch; `arena ledger verify --git` lets anyone check that no forecast was written after its question locked. Failures are recorded as skips, never filled in.
- **Runs itself:** scheduled GitHub Actions jobs, CI-gated promotion to a stable branch, health checks with incident issues, Docker, Kubernetes (kind), dbt and Airflow validated in CI. Live record: "too early to tell" until the statistics can decide.
- **Agent experiments, pre-registered, negative results published:** an LLM that starts from the classical model's forecast and changes it only for evidence (`agent_analyst`) beat the replayed ML model by -0.0095 [-0.0168, -0.0025] on 90 electricity questions (interval below zero; replay, one topic), and by -0.0223 [-0.0478, -0.0012] on 60 Wikipedia-attention questions, but not on crypto (-0.0010 [-0.0027, +0.0006], interval includes zero). The calculator agent (-0.0046 [-0.0210, +0.0127] against the plain agent), the skills agent (-0.0014 [-0.0088, +0.0058] against the calculator agent) and the committee of specialist agents over the A2A protocol (+0.0047 [-0.0077, +0.0190] against the skills agent on 66 questions) did not meet their pre-registered rules (intervals include zero); letting a model see a chart of the same data did not help either (-0.0019 [-0.0117, +0.0083] for the text-plus-chart model, -0.0005 [-0.0102, +0.0083] for the agent with a chart tool, 330 questions), and an agent with a memory of its own track record did not beat the same agent without it (+0.0029 [-0.0037, +0.0092], 330 questions; it called the memory tool on 0.8% of the questions where the rule counted, so nothing is credited to it). Four of these experiments were retired for cost on 2026-11-30; the others run live by the owner's decision, outside the headline board.
- **LLM fine-tuning, measured honestly:** a QLoRA fine-tune of Qwen2.5-1.5B on replayed questions beat its untuned self (-0.0109 [-0.0154, -0.0062]) but not the base rate (+0.0196 [+0.0069, +0.0332]) and not the ML model (+0.0714 [+0.0354, +0.1061]); pre-registered, time-split, negative result published (paired Brier differences, 46 test days). Preference tuning (DPO) also beat the untuned model (-0.0123 [-0.0168, -0.0075]) but was no different from plain fine-tuning (-0.0015 [-0.0032, +0.0005]) and still worse than the base rate (+0.0181 [+0.0054, +0.0311]). The shipped 4-bit GGUF kept almost none of that gain (Brier -0.0013 [-0.0039, +0.0015] against the untuned model, +0.0292 [+0.0160, +0.0427] against the base rate): it runs live as an experiment and the loss from quantisation is itself a finding.
- **Prompt optimisation, pre-registered:** a search over eight prompt variants for the free 1.5B model, chosen on validation data only, beat the live prompt on the frozen test sets (-0.0076 [-0.0135, -0.0017]) but stayed worse than the base rate (+0.0375 [+0.0267, +0.0488]): prompting helps a little, it does not rescue a small model here.
- **A transformer trained from scratch (backtest):** a 446,520-parameter model for tomorrow's 24 hourly prices, trained in three stages on CPU, scores pinball loss 7.262 against 8.299 for LightGBM on 320 test days, but its 80% range covers 71.9% of hours (LightGBM 79.8%), and in euros it is a tie (-1.0 EUR a year on the battery [-6.0, 3.7]). It also runs in your browser ([card](docs/lab/tsfm-own-r1.md), [try it](https://jashd12.github.io/forecast-arena/value.html)).
- **Two more models built from scratch, both negative (evaluation):** a 511,616-parameter byte-level GPT for the yes/no questions scores Brier 0.2631 against 0.203 for the base rate on 90 November questions; a residual transformer over LightGBM (the Uber DeepETA pattern) changes the battery plan by -29.0 EUR a year [-37.9, -21.3]. Both are published as they came out ([GPT](docs/lab/nanoforecaster-r1.md), [residual](docs/lab/residual-tx-r1.md)).
- **Uncertainty and serving:** conformal price bands raise 80% coverage from 71.0% to 79.4% over 7 months; LightGBM models are exported to ONNX with parity tests and served behind a REST endpoint; a cited, offline docs assistant answers 60% of a hand-written question set and refuses 83% of the out-of-scope ones.
- **Serving an open model, benchmarked:** vLLM (continuous batching, OpenAI-compatible API) at 16 concurrent requests answered 8.8 times as many requests per second as the live llama.cpp setup on the same CPU runner (0.3123 against 0.0353), about as fast at one request at a time; its cold start was 120 s against a pre-registered limit of 120 s (not met by a hair). Evaluation only: the live open models stay on llama.cpp.
- **Evaluation engineering, offline and labelled as evaluation:** a gated improvement loop for the agent's prompt (reviewer proposal checked by code, paired day-block accept gate, once-only test split; the first paid round found no prompt that passed the gate), a cost-quality Pareto analysis (20 of 34 points are on a frontier; points are compared only within the same question set (6 sets)), failure clusters of agent traces (k=6 chosen by silhouette 0.479 (seed 0)), a tool audit (702 stored trace lines with 703 tool calls; research-call limit 4), a claim-level evidence check (for the `agent`, of 36 claims 31 supported, 3 contradicted and 2 unverifiable; parser precision unknown until the owner labels a sample) and a read-only SQL analyst whose guard rejects writes, files and other tables (harness check 40/40 on 40 reference queries; the configured API model answered 34 of 40 correctly), plus a USD spending controller that refuses calls it cannot cover ([cards](docs/lab/)).
- **How an inference engine spends tokens (simulation, not a measurement):** a paged-KV, chunked-prefill and prefix-cache simulator replays the project's real prompts (24 requests, 27868 proxy tokens): vLLM-style hash-chain caching saves 5296 prompt tokens (19.0%), SGLang-style radix caching 5575 (20.0%). A serving harness over five engines is pre-registered; its runs are pending (`lab/prereg/serving-r2.md`).
- **Estimates beyond tomorrow, offered only where measured:** 12 of 12 topic-and-lead checks (crypto and currencies, two to seven steps ahead) met the pre-registered calibration rule in a backtest; the site answers a lead only when that rule is met and the live next-day check is not 'not met', and these are estimates, never forecasts of record ([card](docs/lab/horizon-r1.md)).
<!-- highlights:end -->

## Where to look, by role

| If you hire for | Start here | What it shows |
|---|---|---|
| **AI / LLM engineering** | [Evals](https://jashd12.github.io/forecast-arena/evals.html), [LLM page](https://jashd12.github.io/forecast-arena/llm.html), [What I measured about LLMs](https://jashd12.github.io/forecast-arena/llm-engineering.html), [Lab](https://jashd12.github.io/forecast-arena/lab.html) | frozen golden-set evals that caught a truncation bug, tool-using and LangGraph agents, forecasting skills loaded on demand, a committee of specialist agents over the A2A protocol (built and off, pre-registered evaluation), hybrid retrieval with reranking, prompt-injection guards, and a QLoRA fine-tune with its published negative result |
| **ML / MLOps** | [Backtests](https://jashd12.github.io/forecast-arena/backtests.html), [`registry.py`](src/arena/forecasters/registry.py), [`onnx_power.py`](src/arena/forecasters/onnx_power.py) | champion/challenger promotion by a written rule, artefact hashes, ONNX serving with parity tests, CI with Docker, Kubernetes (kind), dbt and Airflow |
| **Data science** | [Leaderboard](https://jashd12.github.io/forecast-arena/leaderboard.html), [Findings](https://jashd12.github.io/forecast-arena/findings.html), [Methods](https://jashd12.github.io/forecast-arena/methods.html) | proper scoring rules, day-block bootstrap intervals, calibration and conformal studies, honest negative results |
| **Cloud / platform** | [`infra/aws/`](infra/aws/), [explainer 18](docs/explainers/18-aws-bedrock.md), [`aws-plan.yml`](.github/workflows/aws-plan.yml), [`gate_due.py`](scripts/gate_due.py) | Terraform, GitHub OIDC without stored keys, a Lambda API on Amazon Bedrock with a monthly spending kill switch, a shadow runner with parity checks, install-free scheduling gates and a plan check on every pull request |
| **LLM inference / serving** | [Explainer 19](docs/explainers/19-inference-engines.md), [explainer 15 (vLLM)](docs/explainers/15-vllm-serving.md), [`serving-r2` pre-registration](lab/prereg/serving-r2.md), [Colab notebook](lab/notebooks/litertlm_qwen4_colab.ipynb) | a simulator of paged KV memory, chunked prefill and prefix caching (labelled simulation), one harness over five engines, hardware checks that record "not runnable" instead of inventing a number, and a vLLM benchmark with its pre-registered limits |

## Experiments lab

Each technique is tried against the project's baselines on questions it never saw, pre-registered, with negative results published. The fine-tune is the clearest example: it learned something (it beats its untuned self) and still loses to a simple baseline and to the gradient-boosted model; the card says so and shows the intervals.

<!-- lab:start -->
| Technique | Status | Card |
|---|---|---|
| **Classical ML and statistics** | | |
| Value of a day-ahead price forecast in euros (backtest, not the live record) | evaluated (not a live score) | [docs/lab/decision-value-r1.md](docs/lab/decision-value-r1.md) |
| Calibration methods compared: identity, Platt, isotonic, beta | evaluated (not a live score) | [docs/lab/calibration.md](docs/lab/calibration.md) |
| Conformal price bands: coverage by month | evaluated (not a live score) | [docs/lab/conformal.md](docs/lab/conformal.md) |
| Stacking with a scikit-learn Pipeline on pandas DataFrames | evaluated (not a live score) | [docs/lab/stacking.md](docs/lab/stacking.md) |
| Price-regime clustering (k-means) as a feature for the next day's mean price | evaluated (not a live score) | [docs/lab/regimes.md](docs/lab/regimes.md) |
| Unsupervised data-anomaly detection on price windows (Isolation Forest) | evaluated (not a live score) | [docs/lab/anomaly.md](docs/lab/anomaly.md) |
| Online learning of which forecaster to trust (Hedge and Thompson sampling) | evaluated (not a live score) | [docs/lab/bandit.md](docs/lab/bandit.md) |
| Off-policy evaluation and a contextual bandit for choosing a forecaster | evaluated (not a live score) | [docs/lab/ope-r1.md](docs/lab/ope-r1.md) |
| Estimates two to seven steps ahead (crypto and currencies, backtest) | evaluated (not a live score) | [docs/lab/horizon-r1.md](docs/lab/horizon-r1.md) |
| Calibration of on-demand estimates (any threshold) | evaluated (not a live score) | [docs/lab/estimates-r1.md](docs/lab/estimates-r1.md) |
| Trained forecaster selector for Ask any question | evaluated (not a live score) | [docs/lab/selector-r1.md](docs/lab/selector-r1.md) |
| Router for Ask any question: rules against a trained intent classifier | evaluated (not a live score) | [docs/lab/router-r1.md](docs/lab/router-r1.md) |
| **LLM agents** | | |
| agent_analyst (starts from the ml forecast) and a calibrated llm_context | evaluated (not a live score) | [docs/lab/analyst-and-calibration.md](docs/lab/analyst-and-calibration.md) |
| Forecasting skills for the tool-using agent | evaluated (not a live score) | [docs/lab/agent-skills.md](docs/lab/agent-skills.md) |
| agent_skills r2: topic-only skills index and skill text matching the new estimate | evaluated (not a live score) | [docs/lab/agent-skills-r2.md](docs/lab/agent-skills-r2.md) |
| agent_quant r2: a better reference estimate and a prompt that may move away from it | evaluated (not a live score) | [docs/lab/agent-quant-r2.md](docs/lab/agent-quant-r2.md) |
| A committee of specialist agents over A2A against one agent with skills | evaluated (not a live score) | [docs/lab/agent-committee.md](docs/lab/agent-committee.md) |
| The committee, version r2 (output budget and reply parsing fixed), against one agent with skills | evaluated (not a live score) | [docs/lab/agent-committee-r2.md](docs/lab/agent-committee-r2.md) |
| agent_committee r3: working repairs, topic guidance for the chair, a skeptic that sees the data | evaluated (not a live score) | [docs/lab/agent-committee-r3.md](docs/lab/agent-committee-r3.md) |
| Does an agent that remembers its own track record forecast better? (walk-forward replay) | evaluated (not a live score) | [docs/lab/agent-memory-r1.md](docs/lab/agent-memory-r1.md) |
| A gated improvement loop for the agent forecaster's system prompt | evaluated (not a live score) | [docs/lab/agent-improve-r1.md](docs/lab/agent-improve-r1.md) |
| The tool-using agents on weather and Wikipedia attention (replay of live days) | evaluated (not a live score) | [docs/lab/tier-c-weather-attention.md](docs/lab/tier-c-weather-attention.md) |
| The tool-using agents on crypto and currency questions (replay from price history) | evaluated (not a live score) | [docs/lab/tier-d-crypto-currencies.md](docs/lab/tier-d-crypto-currencies.md) |
| News tone (GDELT) as a crypto forecaster: sentiment-gdelt-r1 against ml | evaluated (not a live score) | [docs/lab/sentiment.md](docs/lab/sentiment.md) |
| Do models forecast better when they can see a chart of the data? (replay) | evaluated (not a live score) | [docs/lab/vision-charts-r1.md](docs/lab/vision-charts-r1.md) |
| Cost routing: a cheap pair first, the paid model only when they are unsure | evaluated (not a live score) | [docs/lab/routing.md](docs/lab/routing.md) |
| Retrieval: dense vs BM25 vs hybrid with reranking | evaluated (not a live score) | [docs/lab/retrieval-hybrid.md](docs/lab/retrieval-hybrid.md) |
| Vector database: Qdrant against brute-force dense search | evaluated (not a live score) | [docs/lab/vectordb.md](docs/lab/vectordb.md) |
| Guardrails and red-team suite for untrusted tool and news text | evaluated (not a live score) | [docs/lab/guardrails.md](docs/lab/guardrails.md) |
| **Fine-tuning and models built here** | | |
| Our own small transformer for day-ahead prices vs LightGBM (evaluation) | evaluated (not a live score) | [docs/lab/tsfm-own-r1.md](docs/lab/tsfm-own-r1.md) |
| A capped, logged search over the transformer's configuration (evaluation) | evaluated (not a live score) | [docs/lab/autoresearch-r1.md](docs/lab/autoresearch-r1.md) |
| A residual transformer over LightGBM for day-ahead prices (evaluation) | evaluated (not a live score) | [docs/lab/residual-tx-r1.md](docs/lab/residual-tx-r1.md) |
| A tiny byte-level GPT trained from scratch on the yes/no questions (evaluation) | evaluated (not a live score) | [docs/lab/nanoforecaster-r1.md](docs/lab/nanoforecaster-r1.md) |
| QLoRA fine-tune of Qwen2.5-1.5B on replayed power questions | evaluated (not a live score) | [docs/lab/qlora-r1.md](docs/lab/qlora-r1.md) |
| DPO preference tuning of Qwen2.5-1.5B on replayed power questions | evaluated (not a live score) | [docs/lab/dpo-r1.md](docs/lab/dpo-r1.md) |
| Distillation from Claude into Qwen2.5-1.5B (soft-label QLoRA) | evaluated (not a live score) | [docs/lab/distill-r1.md](docs/lab/distill-r1.md) |
| Offline prompt optimisation for the free local model | evaluated (not a live score) | [docs/lab/prompt-opt.md](docs/lab/prompt-opt.md) |
| How the local model's tokenizer reads our prompts (measurement) | evaluated (not a live score) | [docs/lab/tokenizer-study-r1.md](docs/lab/tokenizer-study-r1.md) |
| **Serving and products** | | |
| Serving an open model with vLLM against llama.cpp (CPU runner) | evaluated (not a live score) | [docs/lab/vllm-serving-r1.md](docs/lab/vllm-serving-r1.md) |
| Ask the Arena: tiered chat over the published record | evaluated (not a live score) | [docs/lab/ask-arena.md](docs/lab/ask-arena.md) |
| Ask the project: cited answers over the project documents | evaluated (not a live score) | [docs/lab/docs-assistant.md](docs/lab/docs-assistant.md) |
| Read-only SQL analyst over the public ledger | evaluated (not a live score) | [docs/lab/sql-analyst-r1.md](docs/lab/sql-analyst-r1.md) |
| **Evaluation method** | | |
| Cost against quality: which arms are not beaten on both | evaluated (not a live score) | [docs/lab/pareto.md](docs/lab/pareto.md) |
| Recurring behaviour patterns of the agent, and what they cost | evaluated (not a live score) | [docs/lab/macro-evals-r1.md](docs/lab/macro-evals-r1.md) |
| Tool reliability in the stored live traces | evaluated (not a live score) | [docs/lab/tool-evals.md](docs/lab/tool-evals.md) |
| Are the factual claims in stored rationales true? | evaluated (not a live score) | [docs/lab/claims-r1.md](docs/lab/claims-r1.md) |
| Numeric grounding of model rationales | evaluated (not a live score) | [docs/lab/grounding.md](docs/lab/grounding.md) |
| LLM-as-judge for stored rationales | evaluated (not a live score) | [docs/lab/judge.md](docs/lab/judge.md) |
| LLM judge against the agent's own ratings (not human calibration) | evaluated (not a live score) | [docs/lab/judge-agent.md](docs/lab/judge-agent.md) |
| Two LLM judges compared (not human calibration) | evaluated (not a live score) | [docs/lab/judge-llm.md](docs/lab/judge-llm.md) |
| **Planned** | | |
| Agreement of the LLM judge with human labels | waits for 30 human labels; until then the judge scores are an uncalibrated ranking | - |
| Cost routing with the simpler ml-first rule on fresh days | pre-registered 2026-11-23 (lab/prereg/routing-ml-only.md); evaluated after 2026-12-24 | - |
| Serving engines compared (vLLM, SGLang, llama.cpp, TensorRT-LLM), golden questions | pre-registered 2026-12-04 (lab/prereg/serving-r2.md); the llama.cpp server arm ran (docs/lab/serving-r2.md), the GPU engines are pending | - |
| LiteRT-LM serving of Qwen4-35B-A3B on a Colab GPU | pre-registered (arms H-LR1, H-LR2); pending the owner's Colab run (H75) | - |
| In-browser model tier for Ask the Arena: real-browser test | built and opt-in; tested with a fake engine only, a real-browser test is still open | - |

Live experimental forecasters stay outside the headline board and the ensemble; several missed their pre-registered rules, and four were **retired on 2026-11-30** for cost (their earlier forecasts and cards stay). Each status, the retired list and the cascade router that was **not built** are on the [Lab page](https://jashd12.github.io/forecast-arena/lab.html); see also [what I measured about LLMs](https://jashd12.github.io/forecast-arena/llm-engineering.html) and the [explainer](docs/explainers/06-experiments-lab.md).
<!-- lab:end -->

## An open-source tool from this project

<!-- audit:start -->
**[forecast-audit](examples/forecast-audit/)**: a small offline tool (Python 3.12 standard library only) that asks whether alerts sent from a model's probabilities beat a baseline, including the days the model misses. Two CSV files in, a JSON and an HTML report out.

In 46 historical German evening-price cases the base rate had the better Brier score (0.2337 against 0.2499), yet both models triggered an alert on exactly the same days at a 20% alert threshold; 17 of those alerts were false. Lower Brier is better. This is a replay of frozen records, not a live result. [Read the case](https://jashd12.github.io/forecast-arena/audit.html) or run it:

```bash
make forecast-audit-demo
```
<!-- audit:end -->

<details>
<summary><strong>Tech stack</strong></summary>

<!-- stack:start -->
**Stack:** Python, typing, testing · SQL, DuckDB, Parquet, Polars · dbt · scikit-learn, calibration · LightGBM, Optuna, SHAP · PyTorch · Time-series models · MLOps: MLflow, Evidently, champion/challenger · Statistics · LLM APIs, prompts, structured output · and 24 more in the table below
<!-- stack:end -->

Airflow, kind and dbt are validated in CI; production runs on GitHub Actions.

</details>

<details>
<summary><strong>All backtest results</strong> (model cards)</summary>

<!-- results:start -->
All numbers below are **backtests**: past days replayed through the production code, not the live record. Lower Brier is better; always saying 50% scores 0.25. Generated from the model cards in `docs/models/`.

**Electricity: champion vs baselines** (2025-11-01 to 2026-10-31, 365 days)

| Forecaster | n | Brier | 95% interval | Log score |
|---|---|---|---|---|
| base_rate | 2190 | 0.2466 | [0.2424, 0.2510] | 0.6860 |
| persistence | 2190 | 0.2205 | [0.2107, 0.2302] | 0.6327 |
| ml | 2190 | 0.1930 | [0.1818, 0.2043] | 0.5683 |

**Electricity: LightGBM challenger** (2025-11-01 to 2026-10-31, 365 days)

| Forecaster | n | Brier | 95% interval | Log score |
|---|---|---|---|---|
| base_rate | 2190 | 0.2466 | [0.2424, 0.2510] | 0.6860 |
| persistence | 2190 | 0.2205 | [0.2107, 0.2302] | 0.6327 |
| ml | 2190 | 0.1930 | [0.1818, 0.2043] | 0.5683 |
| ml_lgbm | 2190 | 0.1884 | [0.1773, 0.1997] | 0.5584 |

**Electricity: time-series benchmarks** (2025-11-01 to 2026-10-31, 365 days)

| Forecaster | n | Brier | 95% interval | Log score |
|---|---|---|---|---|
| base_rate | 2190 | 0.2466 | [0.2424, 0.2510] | 0.6860 |
| persistence | 2190 | 0.2205 | [0.2107, 0.2302] | 0.6327 |
| ml | 2190 | 0.1930 | [0.1818, 0.2043] | 0.5683 |
| ts_ets | 2190 | 0.2441 | [0.2263, 0.2616] | 0.7466 |
| ts_sarimax | 2190 | 0.2279 | [0.2181, 0.2377] | 0.6607 |
| ts_chronos | 2190 | 0.2142 | [0.2040, 0.2243] | 0.6227 |
| ts_chronos2 | 2190 | 0.2073 | [0.1970, 0.2181] | 0.6062 |
<!-- results:end -->

</details>

<details>
<summary><strong>Skills and where the code is</strong></summary>

<!-- skills:start -->
| Skill | In this project | Code |
|---|---|---|
| Python, typing, testing | Typed package, mypy, hundreds of unit tests, property-based tests, offline end-to-end run on every push | `src/arena`<br>`tests`<br>`Makefile` |
| SQL, DuckDB, Parquet, Polars | Open data as Parquet; analytics SQL with DuckDB, shown with its queries; the analysis notebook cross-checks DuckDB against Polars on the same files | `src/arena/analytics/sql.py`<br>`notebooks/explore.ipynb` |
| dbt | Staging and mart models with tests (unique, not null, accepted values, foreign keys), built in CI | `analytics/dbt` |
| scikit-learn, calibration | Gradient-boosted quantile regression turned into calibrated probabilities | `src/arena/forecasters/ml_power.py` |
| LightGBM, Optuna, SHAP | Challenger tuned with time-ordered cross-validation; SHAP explanations | `src/arena/forecasters/ml_power_lgbm.py`<br>`src/arena/ops/explain.py` |
| PyTorch | Quantile neural network trained with pinball loss; measured against the champion | `src/arena/forecasters/ml_power_torch.py` |
| Time-series models | ETS, SARIMAX (statsmodels) and a pretrained Chronos-Bolt model as benchmarks | `src/arena/forecasters/ts_bench.py` |
| MLOps: MLflow, Evidently, champion/challenger | Weekly retraining with a written promotion rule, run tracking and drift reports | `src/arena/ops/weekly.py`<br>`src/arena/ops/drift.py` |
| Statistics | Proper scoring rules, day-block bootstrap, Diebold-Mariano test, power analysis, conformal prediction | `src/arena/scoring`<br>`src/arena/ops/explain.py` |
| LLM APIs, prompts, structured output | Versioned prompts, strict JSON answers with one repair, hard daily cost caps | `src/arena/forecasters/llm.py`<br>`src/arena/llm` |
| Agents and tool use | Tool-calling agent with call and time limits and prompt-injection-safe tool output | `src/arena/agent/forecaster.py`<br>`src/arena/agent/tools.py` |
| RAG, embeddings | Local ONNX embeddings, similarity search over past questions with a no-leakage rule | `src/arena/agent/retrieval.py` |
| LangGraph | The agent as a LangGraph state machine (plan, retrieve, research with tools, critique, answer) on the project's own client, so the same budget caps and the fake LLM apply; compared with the hand-written loop on the same model and tools | `src/arena/agent/graph.py` |
| Open-weight models (llama.cpp) | A 1.5B model on the CI runner's CPU, same contract as the API model, no API cost | `src/arena/llm/local.py` |
| LLM fine-tuning (QLoRA, PEFT, GGUF) | QLoRA fine-tune of a 1.5B model on replayed questions with a leak-free time split, pre-registered hypotheses and a published negative result; merged and quantised for CPU serving | `src/arena/lab/finetune/train.py`<br>`src/arena/lab/ft_eval.py`<br>`src/arena/lab/ft_runtime.py` |
| Hybrid retrieval and guardrails | BM25 + dense search fused with RRF and a cross-encoder rerank, a prompt-injection guard with a red-team suite, numeric grounding checks of model rationales | `src/arena/agent/retrieval.py`<br>`src/arena/llm/guards.py`<br>`src/arena/lab/grounding.py` |
| ONNX export and serving | LightGBM quantile models exported to ONNX, parity-tested, served with ONNX Runtime behind a REST endpoint in the container | `src/arena/forecasters/onnx_power.py`<br>`src/arena/api/app.py` |
| Vector database (Qdrant) | Past-question search on Qdrant with the forecast-time rule as a filter inside the store, checked against brute force; tested against a real server in CI | `src/arena/agent/vectorstore.py`<br>`tests/unit/test_vectorstore.py` |
| Cloud as code (Terraform, AWS, S3) | Keyless GitHub OIDC to three scoped AWS roles and a US$10 budget action that denies spend (bootstrap applied in Stockholm); Terraform for an S3 + CloudFront mirror, an opt-in serverless Ask API on an EU-only Bedrock profile with consent, Amazon Ergo as a pre-registered lab arm, and public-data-only parts: a monthly retrain on Fargate Spot, our own model served from Lambda, a Parquet data lake on Athena, a Step Functions state machine and a cost report; planned on every pull request; main stack applied (S3 bucket, CloudFront, ECR) on 2026-12-04 | `infra/aws/main.tf`<br>`infra/aws/bootstrap/main.tf`<br>`.github/workflows/aws-plan.yml` |
| LLM inference engineering (vLLM, KV cache, batching) | A labelled simulator of paged KV memory, chunked prefill and prefix caching, one serving harness over five engines, and a pre-registered engine comparison; the llama.cpp and Lambda arms have run | `src/arena/lab/engine_sim.py`<br>`src/arena/llm/serving_backends.py` |
| Observability (Prometheus, Jaeger, OpenTelemetry) | /metrics with bounded-cardinality labels scraped by Prometheus, OTLP traces stored in Jaeger, both real servers in a CI job | `src/arena/api/metrics.py`<br>`scripts/smoke_observability.sh` |
| TypeScript | The site's scripts are strict TypeScript compiled to single files, including the orchestrator of the Ask the Arena chat; CI fails if the committed output is stale | `site_ts/app.ts`<br>`site_ts/chat.ts`<br>`tools/site-ts/tsconfig.json` |
| Retrieval-grounded chat with refusals | A free in-browser chat over the published record: guard, exact lookup, BM25 document search with citations, decline with the nearest question; evaluated offline for refusals and invented numbers | `src/arena/site/chatpack.py`<br>`site_ts/chat.ts`<br>`tests/unit/test_chat_orchestrator.py` |
| Decision analysis and an open-source tool | forecast-audit: an offline, standard-library-only tool that checks whether alerts from a model's probabilities beat a baseline, with a reproducible German electricity case | `examples/forecast-audit/forecast_audit.py`<br>`examples/forecast-audit/SCHEMA.md` |
| Online learning and unsupervised learning | Hedge expert advice and Thompson sampling to learn which forecaster to trust; Isolation Forest and k-means on price data with their negative results published | `src/arena/forecasters/bandit.py`<br>`src/arena/ops/anomaly.py`<br>`src/arena/lab/regimes.py` |
| pandas and scikit-learn Pipelines | DataFrame views proved equal to the leaderboard, a ColumnTransformer + LogisticRegression stacking pipeline replayed walk-forward | `src/arena/analytics/frames.py`<br>`src/arena/lab/stacking_study.py` |
| LLM evals, tracing, OpenTelemetry | Frozen golden set, prompt A/B, JSON validity and cost; one span per model call, exported as OTLP/JSON with the OpenTelemetry GenAI attribute names, and an opt-in, metadata-only export to LangSmith (EU region) that is off until the owner enables it | `src/arena/evals`<br>`src/arena/llm/tracing.py`<br>`src/arena/llm/otlp.py`<br>`src/arena/llm/langsmith_export.py` |
| MCP | Read-only MCP server so AI assistants can query the benchmark | `src/arena/mcp_server.py` |
| Multi-agent systems, A2A | A committee of specialist agents that talk over the A2A protocol (official SDK, in-process transport) and a read-only A2A agent for the benchmark itself, kept separate from MCP (agent-to-tool); experimental, live outside the headline board: its pre-registered evaluation found no benefit | `src/arena/a2a`<br>`src/arena/agent/committee.py`<br>`tests/unit/test_agent_committee.py` |
| REST and JSON APIs | FastAPI service and a static JSON API with schemas generated from pydantic models | `src/arena/api/app.py`<br>`src/arena/site/api.py` |
| Docker, Kubernetes, Airflow | Image built and API smoke-tested in CI; manifests applied to a kind cluster; DAGs parsed by Airflow (validated in CI, not hosted) | `Dockerfile`<br>`deploy/k8s`<br>`orchestration/airflow` |
| CI/CD on GitHub Actions | Scheduled jobs, promotion to a stable branch after green CI, incident issues | `.github/workflows` |
| Data integrity | Append-only ledger with a daily hash chain; anyone can verify it | `src/arena/ledger` |
| Dashboards and frontend | Streamlit dashboard; static site with an accessible game, checked in Chromium | `apps/dashboard`<br>`src/arena/site`<br>`tools/a11y` |
<!-- skills:end -->

</details>

<details>
<summary><strong>More screenshots</strong></summary>

| Play | Leaderboard |
|---|---|
| ![Can you beat the AI?](docs/img/play.png) | ![Leaderboard heatmap](docs/img/leaderboard.png) |

</details>

## Using it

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

## How it works

```mermaid
flowchart LR
  subgraph Sources
    S1[SMARD power prices]
    S2[DWD weather via Bright Sky]
    S3[Wikimedia pageviews]
    S4[ECB reference rates]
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
  L -. baked copy .-> SH[AWS shadow runner: replays ml]
  AP[Ask API: Lambda + Bedrock + kill switch] -. reads published record .- P
```

**AWS path (optional, additive, applied only by the owner).** GitHub Actions and the ledger stay
the system of record. An AWS stack (Terraform in `infra/aws/`, reached through GitHub OIDC with
no stored keys) holds an opt-in Ask API on Amazon Bedrock behind a US$10 monthly cap and kill
switch, and a shadow runner that replays the `ml` forecaster from a baked copy of the ledger to
check parity. It writes no forecasts and nothing to the ledger
([explainer](docs/explainers/18-aws-bedrock.md)).

Times are the intended ones; GitHub can start scheduled jobs late, so each job is scheduled
many times and a gate lets the first run with work do it (`src/arena/ops/schedule.py`).

1. **Evening (from 16:00 UTC, the day before).** Yes/no questions are generated from live
   public data: German day-ahead electricity prices, the weather at four DWD stations,
   attention to Wikipedia articles, ECB exchange rates and (since 23 November 2026) crypto price moves from CoinGecko. Questions are public from then
   on, so people can answer too.
2. **Morning (before the 09:30 UTC lock).** Every forecaster publishes a probability (and
   any topic the evening missed gets its questions now). The batch is written to the
   ledger and sealed **before the lock**; a forecast written after it would be invalid
   and is recorded as a miss instead.
3. **Resolve (every 3 hours).** When the answers are published, questions are
   resolved with evidence, finished days are sealed into a hash chain, and the site is
   rebuilt.
4. **Scoring.** Brier and log scores, skill against the base rate, calibration, and
   day-block bootstrap intervals. Below 30 official days everything says "too early to
   tell"; a difference is only called supported when its interval excludes zero.

| Forecaster | What it sees |
|---|---|
| `base_rate`, `persistence` | past outcomes of the same question template |
| `ml` | the as-of data; one model per domain (`docs/models/`) |
| `llm_context` (and `llm_plain`, retired 2026-11-27) | the question and the as-of data (plain: the question only) |
| `agent`, `agent_graph` | as `llm_context`, plus read-only tools (plain loop and LangGraph), call limits |
| `llm_local` | the open Qwen2.5-1.5B model on the CI runner's CPU, same prompt as `llm_context` |
| `llm_local_ft` (experimental) | the QLoRA-tuned model, one forward pass, calibrated probability; in no headline board |
| `ensemble`, `human_panel` | later phases |

The LLM forecasters answer a seeded daily sample, so the board compares forecasters only on
the questions they all answered.

Integrity rules: forecasts are written before the answer exists and never backdated; the
ledger is append-only and hash-chained; forecasters only see data available at forecast
time; backtests never mix with live scores; failures are recorded as skips, never filled
with a guess. Details: [Methods](docs/METHODS.md).

## Reproduce it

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

### Quickstart with Docker

```bash
docker compose up --build
```

Then open <http://localhost:8000/docs> for the read-only REST API (it serves the offline
end-to-end ledger; the comment in `compose.yaml` shows how to serve the real record).

The same server also mounts `arena-oracle`, the benchmark as a read-only A2A agent, at `/a2a` (see below).

LLM forecasters only call a real provider inside GitHub Actions, with hard daily caps;
locally and in tests they use a scripted fake.

### Ask the benchmark from Claude (MCP)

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

### Ask the benchmark from another agent (A2A)

MCP connects an agent to tools; the Agent2Agent (A2A) protocol connects an agent to another agent. `arena-oracle` is the benchmark as a read-only A2A agent (official `a2a-sdk`, Apache-2.0): it publishes an Agent Card, answers `list_questions`, `get_question`, `leaderboard` and `explain_method`, refuses advice, stock and personal-data questions, and writes nothing. It is mounted at `/a2a` by the REST API, so the Docker image and the Kubernetes demo serve it, and CI fetches its card and asks it a question. It is not hosted publicly (the site is static).

```bash
.venv/bin/pip install -r requirements/a2a.txt
```

```bash
.venv/bin/arena --ledger-dir _ledger a2a ask --text "who leads on electricity?"
```

The same A2A layer runs the experimental **committee** forecaster (`agent_committee`, off): a chair that calls four specialist agents in-process (`src/arena/a2a/`, `src/arena/agent/committee.py`, [explainer](docs/explainers/11-multi-agent-a2a.md)). Its rules were pre-registered before any run ([`lab/prereg/agent-committee.md`](lab/prereg/agent-committee.md)).

A pre-registered **crowd-mood experiment** tests whether the tone of GDELT news predicts crypto moves beyond `ml` (backtest only, off; [explainer](docs/explainers/12-sentiment.md), [card](docs/lab/sentiment.md), [pre-registration](lab/prereg/sentiment.md)). No Reddit, no X, no stored text.

## Auf Deutsch

Forecast Arena ist ein öffentlicher Forschungs-Benchmark. Jeden Abend entstehen aus
öffentlichen Daten Ja/Nein-Fragen über die nächsten Tage (deutsche
Day-Ahead-Strompreise, Wetter, Wikipedia-Aufmerksamkeit, Wechselkurse). Am Morgen darauf geben Basisrate, ein Gradient-Boosting-Modell,
Sprachmodelle und zwei KI-Agenten ihre Wahrscheinlichkeit ab, **bevor** die Antwort feststeht; alles wird in
ein öffentliches, nur erweiterbares und per Hash verkettetes Protokoll geschrieben und am
nächsten Tag mit dem Brier-Score bewertet. Forschungsfrage: Wann schlägt ein KI-Agent ein
klassisches Modell, und wann nicht? Dazu gehören eine AWS-Umgebung (Terraform, Lambda, Amazon
Bedrock mit monatlicher Kostenbremse) und ein Labor zu Inferenz-Engines (Simulator, vorab
registrierter Vergleich von fünf Servern). Eine Kurzfassung steht auf der Seite
[Auf Deutsch](https://jashd12.github.io/forecast-arena/de.html). Forschungsprojekt, keine
Beratung. (Die deutsche Fassung wartet noch auf eine muttersprachliche Durchsicht.)

## Data and attribution

| Data | Source | Licence / terms |
|---|---|---|
| Day-ahead electricity prices | Bundesnetzagentur \| SMARD.de | CC BY 4.0 |
| Weather observations and forecasts | Deutscher Wetterdienst (DWD), via Bright Sky | CC BY 4.0 |
| Wikipedia pageviews, article metadata | Wikimedia Foundation, Wikidata | Wikimedia API terms |
| Exchange rates | European Central Bank (log returns computed by this project) | ECB terms: free use with source cited |
| News headlines (agent tool) | GDELT Project | free use with citation |
| Crypto prices (built, not live yet) | [Data provided by CoinGecko](https://www.coingecko.com) | CoinGecko API terms, attribution required |

Every external fact the code relies on is listed with its source and date in
[docs/SOURCES.md](docs/SOURCES.md).

## Limitations

The full list is in [docs/METHODS.md](docs/METHODS.md#known-limitations). The most
important: git timestamps are evidence, not cryptographic proof; backtests cannot use
historical forecasts that were never archived; and with few official days, almost every
comparison is "too early to tell".

## How it was built

The project was specified by its owner (`docs/SPEC.md`) and built by an AI coding agent
following an operating manual (`AGENTS.md`), task by task (`docs/project/TASKS.md`), with every design
decision logged in `docs/project/DECISIONS.md` and the agent's state in `docs/project/PROGRESS.md`. The explainers in
`docs/explainers/` describe each component and the questions it should be able to answer. The owner reviewed and merged
every pull request and approved every paid run.

## Documentation

- [Specification](docs/SPEC.md)
- [Methods](docs/METHODS.md)
- [Runbook](docs/RUNBOOK.md)
- [EU and German rules checklist](docs/COMPLIANCE.md)
- [Verified external sources](docs/SOURCES.md)
- [Model cards](docs/models/)
- [Explainers](docs/explainers/README.md): including [AWS and Bedrock](docs/explainers/18-aws-bedrock.md) and [inference engines](docs/explainers/19-inference-engines.md)
- [Code tour](docs/CODE_TOUR.md)
- [Handover briefs](docs/project/handoff/)
- [Human panel setup](docs/PANEL_SETUP.md)
- [Demo script](docs/DEMO.md)
- [Design decisions](docs/project/DECISIONS.md)

## Licence

Code: MIT (see `LICENSE`). Data attributions are listed above and on every page of the site.

</details>
