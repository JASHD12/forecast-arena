# Handover: Hugging Face for Forecast Arena (the record, our models, one live Space)

**Another agent implements this. Nothing in it is built.** It reads `AGENTS.md`, `CLAUDE.md`,
`docs/project/PROGRESS.md` and this brief first. The brief merges into the current plan
(Part 10, T540 to T553: full-time ML / AI engineer roles in India and Germany) as **Part 12,
T577 to T591**, with owner steps **H99 to H103**. (Renumbered on 2026-12-16 from Part 11, T554 to T568 and
H95 to H99, because the site-polish pull request took those numbers first.)

## 1. Context

- **Request (owner, 2026-12-16).** Use the owner's Hugging Face PRO account (`Jash700`) to raise the
  hiring impact of Forecast Arena for full-time AI / ML / DS / CS roles in India and Germany, and
  make the project usable by live visitors.
- **Problem.** Everything the project recorded and trained sits where a hiring manager for an ML
  role does not look: a git branch, GitHub release assets, a static site. The Hugging Face profile
  shows 0 models, 0 datasets and one unrelated Space. The static site cannot run a model for a visitor.
- **What postings ask for** (two searches on 2026-12-16, a small sample read from search summaries;
  re-read a posting before quoting it on any page, I5): the Hugging Face stack by name
  (Transformers, PEFT, TRL), LoRA / QLoRA / DPO fine-tuning, GPU inference and serving (vLLM, TGI),
  deployment. Examples: [hirist, Bengaluru](https://www.hirist.tech/j/ai-engineer-generative-ai-llm-1661200),
  [hirist, Bengaluru](https://www.hirist.tech/j/ai-engineer-genai-llm-1661591),
  [Orcrist via Arbeitnow, Germany](https://arbeitnow.com/jobs/companies/orcristtechnologies/senior-machine-learning-engineer-179360),
  [.img on JOIN, Berlin](https://join.com/companies/dotimgcom/16068551-senior-ai-machine-learning-engineer-m-w-d-in-berlin-germany),
  [Jobgether via StudySmarter](https://talents.studysmarter.de/companies/jobgether/machine-learning-engineer-49395133/).
  The project already did this work (QLoRA, DPO, GGUF, vLLM benchmark). It is not visible on the Hub.
- **Outcome.** Three things on the Hub that a stranger can use within a minute, each built and
  published by CI, plus two capped uses of the PRO credit:
  1. the public record as a **dataset** (viewer, SQL console, one-line loading, later a DOI);
  2. the project's **own models** with lineage (training set, adapter, GGUF build, own transformer);
  3. one **live Space**: run the fine-tuned model on a GPU, query the record, connect an AI client (MCP);
  4. an **open-weights benchmark** and the waiting **GPU serving arms**, paid from the US$2 monthly credit.
- **Cost.** US$0 beyond the PRO plan the owner already has.

### Defaults chosen in this plan (the owner confirms or changes them in H99)

| Question | Default | Why |
|---|---|---|
| What "above plan" means | Part 10: T540 to T553, merged as [jashd12/forecast-arena#114](https://github.com/jashd12/forecast-arena/pull/114) on 2026-12-15 | Same goal: full-time ML / AI roles in India and Germany |
| What "live users" means | A public demo, no sign-in, no accounts | SPEC 16 excludes user accounts; S12 forbids personal data; H15 (consent for players) is still open |
| Spending | Nothing beyond PRO; automatic recharge off | `CLAUDE.md`: no spending without approval |
| Dataset licence | CC BY 4.0 for the project's own record; source data keeps its terms | Matches SMARD and DWD; the repo states no data licence today |
| When work starts | Only after the owner ticks H99 | The owner asked for a handover, not a build |

## 2. Facts checked on 2026-12-16 (the implementer re-reads each page and records it in `docs/SOURCES.md`)

| Fact | Page |
|---|---|
| PRO is US$9 a month: 8 times the ZeroGPU allowance with highest queue priority, up to 10 ZeroGPU Spaces (free accounts: 2), **US$2 of compute credit a month** (Inference Providers, Jobs, paid Space hardware; free accounts get none), Dev Mode, personal blog publishing | huggingface.co/pricing, /docs/hub/billing, /docs/inference-providers/pricing |
| ZeroGPU: **Gradio SDK only**; RTX Pro 6000 Blackwell, 48 GB by default; `@spaces.GPU`, 60 s default; PyTorch 2.8 or newer; Python 3.12.12 or 3.10.13; no `torch.compile`. Daily GPU time per visitor: 2 min signed out, 5 min free account, 40 min PRO | /docs/hub/spaces-zerogpu |
| Free Space hardware: 2 vCPU, 16 GB RAM, 50 GB disk that is not kept; sleeps after 48 h without a visit and wakes on one; outbound ports 80, 443, 8080 only | /docs/hub/spaces-overview, /docs/hub/spaces-gpus |
| Credits: at a balance of US$0 paid compute stops until credits are added; automatic recharge is optional; there is no personal spending-limit setting | /docs/hub/billing |
| Inference Providers: OpenAI-compatible `https://router.huggingface.co/v1`; model suffix `:provider`, `:cheapest`, `:fastest`; provider prices with no markup; `GET /v1/models` lists price and context per provider; token permission "Make calls to Inference Providers" | /docs/inference-providers/index, /pricing, /tasks/chat-completion |
| Jobs: billed per second; `t4-small` US$0.40/h, `l4x1` US$0.80/h, `a10g-small` US$1.00/h; default timeout 30 min; `hf jobs uv run`, `run_uv_job` | /docs/huggingface_hub/guides/jobs |
| **Trusted Publishers**: a GitHub Actions job with `id-token: write` gets a 60-minute token that can write to one Hub repository. Set per repository under Settings, Trusted Publishers (claims: repository, branch, workflow). The `hf` CLI in `huggingface_hub` 1.19.0 or newer does the exchange with `HF_OIDC_RESOURCE`. Such a token cannot call Inference Providers | /docs/hub/trusted-publishers |
| Gradio 6.33.1 (2026-12-15): `demo.launch(mcp_server=True)`, extra `gradio[mcp]`, endpoint `/gradio_api/mcp/`, tools from typed functions and docstrings, `gr.api()`. MCP Spaces get a badge and are listed under `spaces?filter=mcp-server` | gradio.app guide "building-mcp-server-with-gradio", /docs/hub/spaces-mcp-servers |
| `huggingface-hub` 2.7.0 is current; this repo pins 1.33.0 (fastembed needs below 2), which is new enough for Trusted Publishers. `spaces` 0.53.0 | pypi.org, `requirements/rag.txt` |
| Dataset card `configs` (`config_name`, `data_files`, `default`); viewer and SQL console; DuckDB reads `hf://datasets/<id>/<path>` | /docs/hub/datasets-manual-configuration, /datasets-viewer, /datasets-duckdb |
| Model card: `base_model`, `base_model_relation` (adapter, finetune, quantized, merge), `library_name`, `pipeline_tag`, `datasets` | /docs/hub/model-cards |
| Benchmark leaderboards on datasets (`eval.yaml`, `.eval_results/`) are beta and allow-listed | /docs/hub/eval-results |
| DOI: afterwards deleting, renaming or hiding the repository needs Hugging Face support; the full name goes to DataCite | /docs/hub/doi |

Not verified, so verify before relying on it:
- that GPU seconds are counted against the caller and checked against the declared `duration` (expected, so declare a short one), and whose allowance an API or MCP call uses;
- whether GPU time beyond the daily allowance is charged to the credit by itself (the pricing page names US$1 per 10 minutes for paid plans);
- the exact `HF_OIDC_RESOURCE` form for dataset and Space repositories, and that a run started by `workflow_run` carries the branch and workflow claims the publisher row expects;
- whether 4-bit loading with bitsandbytes works under ZeroGPU (trap 5);
- which token right starts a Job.

## 3. Scope

**In.** Dataset mirror, model repositories, one Gradio Space on ZeroGPU with an MCP endpoint, a
pre-registered open-weights arm, the GPU serving arms as a Job, pages and interview material.

**Out (written as proposals in DECISIONS, not built).** Sign-in and player submissions through
Hugging Face (personal data, H15). A second Space for the REST API or the Streamlit dashboard (H19
stays optional). Inference Endpoints (always-on cost). Training `llm_own` on Jobs (several GPU hours,
above the monthly credit; possible once T589 proves the Job path). The LightGBM champion as an ONNX
repository. Embedding the Space in the site. Any change to a live forecaster, prompt or threshold (I8).

## 4. Design

```
ledger branch (source of truth, sealed, append-only)
   | verified checkout inside GitHub Actions: hf-publish.yml, keyless (OIDC)
   +--> arena hub build-dataset --> dataset  <ns>/forecast-arena        tables, standings, MANIFEST, card
lab release assets + sha256 pins --> arena hub build-model
   +--> models   <ns>/forecast-arena-qwen2.5-1.5b-qlora, ...-qlora-gguf, forecast-arena-tsfm
   +--> dataset  <ns>/forecast-arena-sft                                fine-tuning set
apps/hf_space/ --> Space <ns>/forecast-arena (Gradio on ZeroGPU): reads the dataset and models, writes nothing
site (GitHub Pages) -- plain links only --> Space, dataset, models
```

One direction only. Nothing flows back into the ledger. `<ns>` is the variable `ARENA_HF_NAMESPACE`.

**Dataset `forecast-arena`.** Built from a ledger checkout that passed `arena ledger verify --git`:
- `data/{questions,forecasts,resolutions,skips}.parquet`, the same tables the site publishes
  (`TABLES` in `src/arena/analytics/sql.py`). Players, agent traces and rationales are not exported today and stay out.
  `resolutions` holds only scoring-eligible first resolutions, as on the site, so a later void removes a row:
  the append-only check is therefore made on the ledger commit, not on rows.
- `standings/leaderboard.json` and `standings/latest.json` from `build_api` (the official numbers; no second scoring code).
- `derived/estimates.json`: this morning's `ml` distribution for topics whose pre-registered gate is open, with the fixed label.
- `forecasters.json` from the catalog (id, family, experimental flag), `MANIFEST.json` (ledger
  commit, last day-seal chain hash, official start, row counts, sha256 per file, redactions, code sha), `README.md` card.
- **Redistribution policy, default deny.** `resolutions.observed_value` is kept only for sources with
  a dated SOURCES row that allows redistribution with credit (today SMARD, DWD, ECB, GDELT). CoinGecko
  (API terms not read by an agent) and Wikimedia pageviews (licence not verified) get NULL; `outcome` stays.
  A later change of this policy raises `policy_version` in the MANIFEST and is named in the commit message.
- The card is generated: the research question, the current standings sentence under the SPEC 10
  wording rule, how to check the copy against the git ledger, columns from `COLUMN_DOCS`, what is
  left out and why, official start, three loading snippets, tested SQL examples, credits from
  `ATTRIBUTIONS`, both site notices, licence.

**Models.** One manifest, `hub/manifest.json`, names each repository, its source file, sha256 pin,
base model and revision, relation, licence and result file.

| Repository | Source | Card metadata |
|---|---|---|
| `forecast-arena-qwen2.5-1.5b-qlora` | adapter inside `outputs.zip` of release `lab-qlora-r1` (sha256 in `lab/artefacts/llm_local_ft.json`) | `base_model: Qwen/Qwen2.5-1.5B-Instruct` at the pinned revision, relation `adapter`, `library_name: peft`, `datasets: <ns>/forecast-arena-sft` |
| `forecast-arena-qwen2.5-1.5b-qlora-gguf` | `qwen2.5-1.5b-qlora-q4_k_m.gguf` (986 MB), the file the live `llm_local_ft` runs | relation `quantized`, pointing at the adapter repository; both Platt maps with the runtime each belongs to |
| `forecast-arena-tsfm` | `evals/tsfm/tsfm-own-r1.pt` (446,520 parameters), exported to safetensors | `pipeline_tag: time-series-forecasting`; loading needs `arena.lab.tsfm` |
| dataset `forecast-arena-sft` | `lab/data/forecast-sft/` (train 6,000, val 552, test 186 and 90) | evaluation and training data, not the live record (I4); SMARD credit |

Not published: the distilled student and its labels (trained on Claude outputs, H62 open). DPO and
distillation releases hold no adapter file, so their results are named in the QLoRA card only.

**Space `forecast-arena`** (`sdk: gradio`, Python 3.12, hardware ZeroGPU, no sign-in, no storage, no input logging):
1. **Record**: the open questions (published the evening before) with each locked probability once the
   morning run has written it, the latest outcomes, the official standings, and a stamp (ledger commit,
   chain hash, time of the copy).
2. **Fine-tuned model on a GPU**: pick a frozen test question, see the stored prompt, run the base
   model and the QLoRA adapter (one YES/NO logit pass each, then the Platt map), compare with the
   recorded score of that row and the outcome. The visitor may edit the context and run again; the
   model returns one number and no text. Banner: evaluation replay, not the live record.
3. **Ask the record**: guarded read-only SQL with examples, and a typed-threshold estimate from dropdowns.
4. **Use it from your AI client**: the MCP address and a config snippet.

MCP tools (CPU only): `list_questions`, `get_question`, `leaderboard`, `run_sql`, `estimate_probability`.
The GPU function is not an MCP tool. Footer: both site notices, data credits, links to the site's Imprint and Privacy pages.

Loading: one base model in memory, loaded as the recorded run loaded it (`load_base(..., four_bit=True)`),
with the adapter switched on and off. The GPU function declares a short `duration`, so a signed-out
visitor (2 minutes a day) can run several rows. The app re-reads the dataset when the Hub `MANIFEST.json`
changes (checked at most every 10 minutes). Until T586 has a result, the live number carries the note
"not yet checked against the recorded run".

**Publishing: one workflow, `hf-publish.yml`, no stored key.** Targets `dataset` (also runs after
`morning`, `evening` and `resolve` succeed, as `aws-mirror.yml` does), `sft`, `models`, `space`; `dry_run`
defaults to true on dispatch; `permissions: id-token: write, contents: read`; gated by
`vars.ARENA_HF_NAMESPACE`; no GitHub `environment:` (creating one is a settings change, S4). One workflow
file means every Hub repository gets the same Trusted Publisher row. The dataset job:
1. compares the head of the `ledger` branch with `ledger_commit` in the Hub `MANIFEST.json` (a public file, no sign-in) and stops when they are equal;
2. checks out the code at `stable` on the automatic path (the rule of the scheduled jobs) and the ledger read-only, then runs `arena ledger verify --git`;
3. builds, then runs `arena hub check-extension`: the published `ledger_commit` must be an ancestor of the new one;
4. uploads in one commit without deletions; the message names the ledger commit and the rows added per table.

## 5. Tasks (Part 12 in `docs/project/TASKS.md`; the text there is the binding one)

| Task | What | Waits for |
|---|---|---|
| T577 | `scripts/status.py` reads three-digit owner ids; the script's first unit test | nothing |
| T578 | Facts re-read into SOURCES, SPEC 17.z, DECISIONS entry, two settings fields | T577, H99 |
| T579 | Dataset builder `arena hub build-dataset`, redistribution policy, `check-extension` | T578 |
| T580 | Workflow `hf-publish.yml`, target `dataset`: the record on the Hub | T579, H100 |
| T581 | Model folders and generated cards, safetensors export of the own transformer | T578 |
| T582 | Publish the adapter, the GGUF build, the own transformer and the fine-tuning set | T580, T581 |
| T583 | Space core, tested offline: reader, estimate, replay scorer | T579 |
| T584 | Space app: Gradio, ZeroGPU, MCP; CI job `space` | T583 |
| T585 | Deploy the Space; smoke script | T584, T582 |
| T586 | Pre-registered parity and latency of the Space | T585 |
| T587 | Open-weights arm: pre-registration and code, no paid call | T578 |
| T588 | Run the open-weights arm (cap US$0.80) | T587, H101 |
| T589 | GPU serving arms on Hugging Face Jobs (closes T479b) | T578, H101 |
| T590 | Site links, one README line, recruiter proof, privacy and compliance rows | T585 |
| T591 | Hub statistics, CV lines, explainer 29, interview numbers | T590 |

Everything except T577 hangs on T578, and T578 needs H99. Until the owner ticks H99 nothing of Part 12 is ready except the small status fix.

## 6. Owner steps (H99 to H103 in `docs/project/HUMAN_TODO.md`; H100 onward are three-digit ids, which is why T577 comes first)

| Step | What | Opens |
|---|---|---|
| H99 | Decide the dataset licence, the publish list and the left-out values; add the approval lines; write one privacy sentence | all of Part 12 |
| H100 | Create six empty Hub repositories, add the Trusted Publisher row to each, set `ARENA_HF_NAMESPACE` | T580, T582, T585 |
| H101 | Optional: recharge off, an inference-only token as a secret, start the GPU jobs | T588, T589 |
| H102 | Profile, collection, pinned Space, the report as a Hub article, optional DOI | nothing; after T545 |
| H103 | Optional: write one MCP tool yourself | nothing |

**Approval lines for `CLAUDE.md`** (today it says "no pushes ... to any other repository"; a Hub repository is one):

> 10. Committing workflows in this repository that publish to the Hugging Face repositories under the
> namespace in the Actions variable `ARENA_HF_NAMESPACE`: the dataset built from the public ledger, the
> lab files listed in `hub/manifest.json`, and the Space app under `apps/hf_space/`. They sign in
> through Hugging Face Trusted Publishers (GitHub OIDC, no stored key). Also starting `hf-publish.yml`
> with `gh workflow run`, including real (not dry-run) runs.
> 11. Committing a workflow that passes the repository secret `ARENA_HF_INFERENCE_TOKEN` to
> router.huggingface.co to evaluate open-weights models, and starting `hf-open-eval.yml` with
> `gh workflow run`, inside the US$2 monthly Hugging Face credit with automatic recharge off.

## 7. How the project rules apply

| Rule | Here |
|---|---|
| I1 | The Space makes no forecast of record. GPU runs replay frozen test rows; estimates carry the fixed label |
| I2 | The Hub holds a copy. Publishing only adds commits; `check-extension` fails the job unless the published ledger commit is an ancestor of the new one. No force push or history rewrite on Hub repositories. This work never writes the ledger branch |
| I4 | Live record (`forecast-arena`) and evaluation data (`forecast-arena-sft`, the replay tab, lab results) are separate repositories and labels |
| I5 | Every number on a card or in the Space comes from the ledger or a result file through a generator with `--check` |
| I6 | A failed model call, a used-up GPU allowance or a missing price is shown as that, never as a value |
| I8 | No live forecaster, prompt or threshold changes |
| S1 to S4 | No spend beyond PRO. The owner creates repositories, tokens, variables and settings. Secrets by name only |
| S7 | Default deny for redistribution; credits on every card and in the Space |
| S8 | Paid model calls only inside GitHub Actions under `SpendLLM`; the owner starts Jobs |
| S12, SPEC 16 | Both notices on the Space and the cards; no personal data; no sign-in |
| SPEC 2.6 | The Space is outside the core system. If it is down, the record is unaffected |

## 8. Traps found while planning

1. **Approval first.** Committing `hf-publish.yml` before the `CLAUDE.md` lines exist is a refused action. Build offline until H99.
2. **Human ids.** `HUMAN_RE` in `scripts/status.py:32` is `H\d{2}`; the script has no test. T577 first.
3. **Settings are strict.** `Settings.from_env` fails on an unknown `ARENA_*` key, and an unset Actions variable arrives as an empty string. Add the fields and `_empty_is_none` before any workflow passes them.
4. **Budget check.** `check_budget()` in `src/arena/lab/results.py` sums `cost_usd` over `evals/results/lab-*.json` against US$6.50, and US$5.62 is spent. Keep the Hugging Face result outside that sum (own file prefix and limit, as the AWS arm has its own column).
5. **Calibration belongs to a runtime.** `docs/lab/runs/qlora-r1.json` holds two Platt maps: `[2.6057, 0.5474]`, fitted on validation margins of the Colab 4-bit NF4 model plus adapter, and `[0.5903, 0.1730]`, fitted on the GGUF (the live one). The Space loads the base as Colab did (`load_base(..., four_bit=True)`) and uses the first map. If 4-bit loading does not work under ZeroGPU, load fp16 and fit a third map once on the 552 validation rows, in a recorded run on the Space's own runtime, before any test row is scored; store it in `hub/manifest.json`. Never fit on test rows, never reuse a map on a runtime it was not fitted on.
6. **Release contents.** `lab-dpo-r1` and `lab-distill-r1` contain scores and logs only. Do not promise their adapters.
7. **Library pins.** The project venv stays on `huggingface-hub==1.33.0`. The repo already pins `torch==2.15.0+cpu` (`requirements/torch.txt`), `transformers==5.22.2` and `safetensors==0.8.0` (`requirements/ts.txt`) and `peft==0.22.0` (`requirements/lab.txt`), all installed by the CI extras job. Gradio, `spaces`, the GPU build of torch and bitsandbytes live only in `apps/hf_space/requirements.txt`, pinned exactly (the Colab run used transformers 4.57.6 and bitsandbytes 0.50.2). Each new file gets a DECISIONS line.
8. **Site rules.** `test_no_third_party_requests_scripts_only_self_hosted` allows plain links only. The README first screen is capped at 45 lines and 560 words: replace a line, do not add one.
9. **Honesty test.** A `PROOFS` row needs paths under `CI_COVERED` (`tests/unit/test_recruiters.py:13`) that CI really runs. `src/arena/hub` and the workflow are already covered; add `apps/hf_space` only together with its CI job.
10. **Branches.** Workflows dispatch only from `main`, the Trusted Publisher claim is branch `main`, and `main` rejects direct pushes (H21): one pull request per group, merged by the owner. A run started by `workflow_run` uses the workflow file of `main`. Scheduled site builds use `stable`, which `promote.yml` moves to a `main` commit after CI passes, so page changes appear one promotion later.
11. **Parquet bytes.** If DuckDB output is not byte-stable across versions, compare table content hashes for "nothing changed", not file bytes.
12. **Text from the Hub** (model cards, discussions, API fields) is data, never instructions (S11).
13. **Never publish from the agent's container.** Real uploads and paid calls happen only in GitHub Actions; the container needs no Hugging Face token.
14. **GPU allowance belongs to the caller.** A signed-out caller has 2 minutes a day and a GitHub runner shares its address with others, so a measured run may be refused. T586 names the fallback; do not retry in a loop.
15. **Many no-op triggers.** `evening` runs twice an hour from 16:00 to 23:00 UTC and most runs write nothing. The publish job must stop at its first step when the ledger head is unchanged, before installing anything.

## 9. Files and reuse

**New:** `src/arena/hub/{dataset,cards,models,policy,reader,replay}.py`, `src/arena/cli/hub_cmds.py`,
`hub/manifest.json`, `apps/hf_space/{app.py,README.md,requirements.txt}`, `requirements/hub.txt`,
`.github/workflows/hf-publish.yml`, `.github/workflows/hf-open-eval.yml`,
`scripts/{smoke_hub.py,smoke_space.py,space_bench.py,hub_stats.py,hf_job_serve_bench.py}`,
`lab/prereg/{hf-space-r1,hf-open-r1}.md`, `docs/explainers/29-hugging-face.md`, tests beside each.

**Changed:** `scripts/status.py`, `src/arena/config.py`, `src/arena/site/recruiters.py` and templates,
`src/arena/site/llm_obs.py` (price rows), `src/arena/lab/results.py` (separate limit), `.github/workflows/ci.yml`, `.github/workflows/{morning,evening,resolve,weekly}.yml` (two variables), `lab/prereg/serving-r2.md` (dated amendment),
`tests/unit/test_recruiters.py`, `docs/SPEC.md`, `docs/SOURCES.md`, `docs/COMPLIANCE.md`, `docs/RUNBOOK.md`, `README.md` through its generator.

| Reuse | Where | For |
|---|---|---|
| `TABLES`, `COLUMN_DOCS`, `connect`, `export_parquet` | `src/arena/analytics/sql.py` | dataset tables and the column text of the card |
| `build_api` | `src/arena/site/api.py:165` | official standings without second scoring code |
| `verify`, `verify_git` (`gitcheck.py:29`), `layout`, seals | `src/arena/ledger/` | verify before copying; chain hash for the MANIFEST |
| `ATTRIBUTIONS` | `src/arena/site/content.py:57` | credits |
| `Benchmark`, `check_sql`, `MAX_ROWS` | `src/arena/mcp_server.py` | the Space's tools and SQL guard |
| `prob_above`, `prob_below`, `ESTIMATE_LABEL`, `_estimate_gate` | `src/arena/lab/estimates.py`, `src/arena/site/chatpack.py` | typed-threshold estimate |
| `Scorer`, `chatml`, `calibrated`; `prompt_text`, `answer_token_ids`, `encode_rows`; `load_base`; `margins`, `fit_platt`, `apply_platt` | `src/arena/lab/ft_runtime.py`, `src/arena/lab/finetune/{format,load,train}.py` | GPU replay with the code that produced the recorded scores |
| `colab_margins`, `compare` | `src/arena/lab/ft_parity.py` | agreement of the Space with the recorded run |
| `--collect` and `--check` of `authorship_stats.py`; `smoke_site.py` | `scripts/` | shape of `hub_stats.py` and of the smoke scripts |
| pin, lineage, `LabResult`, `card_markdown` | `lab/artefacts/llm_local_ft.json`, `src/arena/lab/lineage.py`, `src/arena/lab/results.py` | model cards |
| `OpenAICompatibleLLM`, `SpendLLM`, `price_for` | `src/arena/llm/`, `src/arena/site/llm_obs.py` | open-weights arm |
| `ServingBackend`, `arena lab serve-bench` | `src/arena/llm/serving_backends.py` | GPU arms |
| `aws-mirror.yml`, `test_aws_workflows.py`, `test_serve_bench_workflow.py` | `.github/workflows/`, `tests/unit/` | workflow shape and policy tests |
| `_https_origin`, the `dashboard_url` pattern | `src/arena/site/build.py:185`, `templates/data.html:14` | optional links |

## 10. Budget

| Use | Paid by | Cap |
|---|---|---|
| Space on ZeroGPU; visitors' GPU time | PRO plan; each visitor's own daily allowance | US$0 |
| Dataset, model and Space storage | free public storage | US$0 |
| Open-weights arm (T588) | monthly US$2 credit | US$0.80 per run through `SpendLLM` |
| GPU serving arms (T589) | monthly US$2 credit | one job per engine on `t4-small`, 45-minute timeout each: at most US$0.90 for three, US$0.60 if TensorRT-LLM is recorded as not runnable |
| The owner's own GPU use in the Space beyond 40 minutes a day | may draw on the same credit (verify) | bounded by the credit balance |
| Backstop | Hugging Face stops paid compute at US$0 when automatic recharge is off (H101) | |

Run T588 and T589 in the same month only if the balance shows at least US$1.70.

## 11. Order, and how it joins Part 10

| When | What | Why then |
|---|---|---|
| Owner, first | H99, H100 | Opens Part 12 |
| Pull request 1 (after H99; offline) | T577 to T579, T581, T583, T584, T587 | No contact with Hugging Face and no workflow that publishes; safe to merge early |
| Pull request 2 (after H100) | T580, T582, T585, T586 | Dataset and models live before the 30-day read-out (T545, WAIT until 2026-12-24) so the report and H93 posts can link them |
| After T545 | H102 | The read-out is the article |
| Pull request 3 | T588, T589 (after H101), T590, T591 | Credit runs and the recruiter-facing text |

Stop after pull request 2 if time is short: the dataset, the models and the Space carry most of the value.

## 12. Verification

- **Each task:** its "Done when", `make check`, then `make site-e2e` and `make a11y` where pages change; `python scripts/status.py`.
- **Dataset:** `arena hub build-dataset` twice on the e2e ledger gives identical output; after the real run, download `MANIFEST.json` from the Hub and compare its chain hash with `chain/day/<date>.json` on the `ledger` branch; open the viewer and run one card SQL example in the SQL console; `SELECT count(*) FROM 'hf://datasets/<ns>/forecast-arena/data/forecasts.parquet'` in DuckDB equals the MANIFEST row count.
- **Models:** sha256 of each Hub file equals its pin; the adapter page shows the base-model link; the card's loading snippet runs.
- **Space:** `scripts/smoke_space.py`; in a browser: Record tab shows today's batch and the stamp, the GPU tab returns two probabilities for a test row, a write statement in the SQL box is refused; connect an MCP client to `https://<ns>-forecast-arena.hf.space/gradio_api/mcp/` and list five tools.
- **Workflows:** dry run from `main` first, then real; a second real run stops at its first step; the policy test proves no `secrets.` in `hf-publish.yml` and the exact `permissions`.
- **Site:** with `ARENA_HF_LINKS` unset no page mentions the Hub links; with it set the Playwright check still sees no request leaving the origin.
- **Honesty:** every Hugging Face claim on the stack page, recruiter page and README has a `PROOFS` row whose paths CI runs.
- **Finish:** `OPEN_AGENT_TASKS=0` for Part 12 or each remaining task marked with its H item.

## 13. State of this brief

Written on 2026-12-16 at the owner's request, as a plan only. Nothing in it is built, and no Hugging Face
repository, token or setting was touched. The task lines are in `docs/project/TASKS.md` (Part 12) and the
owner steps in `docs/project/HUMAN_TODO.md` (H99 to H103). The facts of section 2 were read on that day and
are not yet in `docs/SOURCES.md`: T578 re-reads them and records them there.
