# HANDOVER 2026-12-06: what Forecast Arena takes from Karpathy's seven repos

For another agent to implement. Read `AGENTS.md`, `CLAUDE.md`, `docs/project/PROGRESS.md`, this file, and `docs/project/handoff/industry-ml-patterns.md` (Part A1) first.

**Depends on PR #106** (branch `claude/hiring-impact-1796600500`). Start only after it is merged: `industry-ml-patterns.md`, `power_profile.py`, `decision_value.py`, `value.html` and `charging.ts` exist only there until then.

## Context
The owner asked which ideas, knowledge or code from Karpathy's repos (micrograd, nn-zero-to-hero, minbpe, nanoGPT, llm.c, nanochat,
autoresearch) can improve this project. Two needs drive it: models of our own, and depth that an AI/ML/DS hiring manager in Germany notices.
**Owner decision (2026-12-06): free only.** Everything runs on CPU, in GitHub Actions, or in an owner-run free Colab session. The paid nanochat GPU run is
written up as a proposal and is not built.

### Facts read on 2026-12-06 (put them in `docs/SOURCES.md` with this date; the implementer re-checks the pinned commit)
- **Licences:** all seven repos state the MIT licence. For autoresearch the statement is only in the README; there is no LICENSE file, so record that.
- **Copied code:**
  - Any copied or adapted code keeps Karpathy's copyright notice.
  - The licence goes under `third_party/licenses/karpathy-<repo>.txt`.
  - A file header names the source repo and the commit.
  - Ideas without copied code are cited only.
- **micrograd:** a scalar autograd engine of about 100 lines plus a neural-net library of about 50 lines.
- **nn-zero-to-hero:** 8 lectures, from backprop to a GPT and a tokenizer.
- **minbpe:**
  - Byte-level BPE with Basic, Regex and GPT4 tokenizers; CPU only (about 25 s on an M1).
  - It warns that `allowed_special` must be explicit, or untrusted text can turn into special tokens.
- **nanoGPT:**
  - `model.py` and `train.py` are about 300 lines each.
  - A CPU run on Shakespeare (characters) takes about 3 minutes and reaches loss 1.88.
  - It is deprecated in favour of nanochat.
- **llm.c:** GPT-2 training in plain C and CUDA, with each kernel tested against a PyTorch reference.
- **nanochat:**
  - Covers tokenizer, pretraining, SFT, RL (`chat_rl.py`), evaluation (CORE, `val_bpb`, ARC, GSM8K, HumanEval, MMLU) and a KV-cache engine.
  - One dial, `--depth`, sets everything else. The optimiser is Muon + AdamW.
  - A GPT-2-capability model costs about US$48 (about 2 hours on 8×H100), or about US$15 on spot instances.
  - `runs/runcpu.sh` gives a tiny CPU model, with the warning "You will not get strong results".
- **autoresearch:**
  - An agent edits only `train.py`. The evaluator in `prepare.py` is fixed; the metric is `val_bpb`.
  - Each training run has a 5-minute wall-clock budget, and runs over 10 minutes are killed.
  - It commits and then keeps or `git reset`s each change, and logs every run in `results.tsv` (commit, val_bpb, memory, keep/discard/crash, description).
  - The simplicity rule: a tiny gain that adds hacky code is not worth it.
  - It needs one NVIDIA GPU and does not support CPU.

### What already exists (reuse; do not duplicate)
- **Torch models:**
  - `src/arena/forecasters/ml_power_torch.py`: `QuantileNet`, `QuantileHead`, `_pinball`.
  - torch is pinned as `requirements/torch.txt` `torch==2.15.0+cpu`. `tokenizers==0.23.3` is in `ts.txt`. No tiktoken or sentencepiece is pinned.
  - No transformer code is in `src/`.
- **Own-LLM work:**
  - `src/arena/lab/finetune/` (QLoRA, DPO loss, Yes/No logit margin, Platt).
  - `own_reward.py` (Brier reward), `own_dataset.py` (`split_by_days`, `assert_no_leak`), `own_corpus.py`.
- **Training data:** `lab/data/forecast-sft/` (6,000 training rows plus val, `test_oct` and `test_nov`). The docs hold about 234k words.
- **Local LLM:** `src/arena/llm/local.py` (Qwen2.5-1.5B Q4_K_M GGUF through llama.cpp, `create_chat_completion`).
- **Evaluation and promotion:**
  - `src/arena/lab/improve_loop.py::gate`, a pre-registered accept/reject gate.
  - `lab/retrain.py::decide`, which is promote-or-keep.
  - `scoring/stats.py::day_block_bootstrap`.
- **Lab results:** `LabResult` and `COLUMNS` in `src/arena/lab/results.py`. Preregistrations go in `lab/prereg/`.
- **Euro value (PR #106):**
  - `src/arena/lab/power_profile.py` (hourly 13-quantile profile, `pinball`, baselines).
  - `src/arena/backtest/decision_value.py`.
  - `value.html` with `site_ts/charging.ts`.
- **Planned but not built:** `tsfm_own` (handover industry-ml-patterns Part A1, planned at `src/arena/lab/tsfm/`, which does not exist).
- **Numbering:** the highest task is T512; the highest explainer is 24.

## Rules for the executing agent (break none)
- **Branch and PR:** a fresh `claude/` branch from main; one PR per K-group; never merge; never push main. Task ids from T513, one commit each, `T###: summary`.
- **Integrity:**
  - I3: as-of features only. Splits by day: train < validation < test.
  - I4: lab and backtest results are labelled everywhere.
  - I5: every number comes from a result file.
  - I8: nothing is tuned on the live record, and every new forecaster has a config flag that defaults to off.
- **Preregistration:** pre-register in `lab/prereg/` before the first real run. Each prereg includes the number of trials allowed (K2).
- **Spend:** zero. No new accounts (S2). No new dependency without a DECISIONS line; plain torch and numpy are enough.
- **S9 (no autonomous agents or daemons):** the K2 loop proposes changes with a **deterministic search over a declared configuration space**, not an LLM agent.
  - An LLM-proposer mode may exist only as an owner-started option (owner item), never started by the implementing agent.
- **S5 (no destructive git):** the K2 loop never uses `git reset` or commits per experiment. It keeps candidates as files under `out/autoresearch/<run>/`, plus a `best.json` pointer.
- **Checks:** `make check` green before each push, and `scripts/readme_sections.py --check` after adding tests or workflows.

## Items (priority order: hiring value per hour of work, all zero spend)

### K0. Special-token injection check (lesson from minbpe). Small, integrity, do first.
- **Risk:** untrusted text such as news titles, Wikipedia titles or tool results reaches the local LLM through the chat template. If a title contains
  `<|im_start|>` or `<|im_end|>`, it could be tokenised as a control token. That is a prompt-injection path, which S11 covers.
- **Do:**
  - Find out (test first) whether `LlamaCppLLM` (`src/arena/llm/local.py`) and the fine-tune formatting (`lab/finetune/format.py`) parse special tokens
    inside message content.
  - If they do, add a sanitiser in the shared prompt builder that neutralises the special-token strings of the pinned model.
  - Add the sanitiser as a NEW prompt or formatter version only if a live output would change (I8). Otherwise it is a pure input-hygiene fix, with a
    test proving byte-identical prompts on the golden sets.
- **Tests:**
  - A title containing every special string of the Qwen template gives no special token ids after formatting. Use the tokenizer from
    `tokenizers` if pinned, else a fixture of token ids recorded once.
- **Done when:** the tests pass, and a DECISIONS line records the finding (even "already safe").

### K1. `tsfm_own` built the nanoGPT way: our own transformer from scratch (implements handover Part A1, priority P1.4). Highest impact.
- **What:** a small decoder-only transformer for time series, written in plain torch in the style of nanoGPT `model.py` (about 300 readable lines).
  - Input: patches of 8 to 24 hours (a linear patch embedding instead of token embeddings) plus calendar embeddings.
  - Body: causal self-attention, MLP, pre-LayerNorm and weight tying where it applies.
  - Output: the 13-quantile head of `ml_power_torch.QuantileHead`, sorted so quantiles never cross.
  - Size is set by one `depth` dial (nanochat): width = 64 × depth, heads = depth.
  - Target: 0.1 M to 3 M parameters, trainable on CPU in minutes.
- **Corpus:**
  - Cached SMARD hourly prices from 2018-10 onward (`power_profile.load_cached_days`).
  - Optionally other cached public series: load, Open-Meteo, Wikipedia pageviews, ECB FX.
  - Only windows before the validation start (I3). The manifest's sha256 goes in the prereg.
- **Stages, named as in nanochat:**
  - **Pretrain:** next-patch quantile prediction (pinball) on all series. Report a `val_pinball`, and also CRPS, our analogue of `val_bpb`.
  - **Mid-train:** German power only, longer context of 7 to 14 days.
  - **Post-train:** a day-ahead head that fits the F1 task (24 hourly quantiles of day D from information known at B 09:30 UTC, the same
    `power_profile` features and splits), plus Platt calibration where a yes/no probability is needed.
  - Multi-teacher distillation (Chronos, from Part A1) is an optional later arm. It is not needed for K1.
- **Evaluation:**
  - Same splits as `decision-value-r1`. Pinball and 10–90 coverage against the LightGBM profile model and the baselines.
  - **€ value through `backtest/decision_value.py`**, so the result reads "our own transformer saves €X vs LightGBM's €Y".
  - The test year is used once.
- **Report card (nanochat):** `out/tsfm/<run>/report.md` with environment, git sha, data hashes, parameters, steps, wall time and every metric.
  The `LabResult` (`evals/results/lab-tsfm-own-r1.json`) and the card `docs/lab/tsfm-own-r1.md` are generated from it.
- **Pieces:**
  - `src/arena/lab/tsfm/model.py`, `data.py`, `train.py` and `report.py`.
  - The CLI `arena lab tsfm pretrain|midtrain|posttrain|eval`.
  - The flag-off forecaster `tsfm_own`, if it is useful for the yes/no power questions through `cdf_from_quantiles`, with a pinned artefact json.
  - The prereg `lab/prereg/tsfm-own-r1.md`.
- **Tests:**
  - Shapes; a causal mask (a future patch cannot change a past output).
  - Determinism: same seed, same weights hash.
  - A leakage test: no window after the split date.
  - A tiny training run in `make check`, under 20 s.
  - Quantiles never cross.
- **Honest framing:** if LightGBM wins, publish that.

### K2. `arena lab autoresearch`: the autoresearch loop, made reproducible and safe. High impact.
- **What:** the autoresearch pattern applied to K1. Keep:
  - a fixed evaluator (frozen splits and metric);
  - one editable space;
  - a fixed budget per experiment;
  - keep or discard against the best so far;
  - a results log of every run;
  - the simplicity rule.
- **Adaptations:**
  - **Budget:** a fixed number of training samples or steps, not wall-clock, so runs are reproducible on any CPU. Wall time is recorded too.
  - **Proposer:** a deterministic seeded search over a declared configuration space, so no autonomous agent (S9).
    - Space: depth, patch length, context, learning rate, warm-up, weight decay, dropout, AdamW vs Muon.
    - Muon is adapted from nanochat `optim.py` with the MIT notice. It needs its own unit test against a hand-computed step.
    - Search method: successive halving or random search; no new dependency.
  - **Keep/discard:** by files, never git (S5).
  - **Log:** `results.tsv` with the columns `run_id, config_hash, val_pinball, params, seconds, status(keep|discard|crash), description`.
    It is published in full, including crashes and discards.
- **Overfitting guard (what autoresearch lacks):**
  - Selection happens on validation only.
  - The prereg fixes the maximum number of trials (for example 40) and states it on the card.
  - The best config is scored ONCE on the test year, and its euro value is computed.
  - The card shows the validation-to-test gap, which measures optimism from selection.
- **Optional owner arm:** a `program.md` that lets the owner start their own Claude Code session as the proposer, which edits only
  `src/arena/lab/tsfm/train_config.py`. It is documented, never started by the agent, and runs under the same trial cap and the same single test evaluation.
- **Runs:**
  - Locally, or in a manual workflow `autoresearch.yml` on a free CPU runner (dispatch only; check the current action major versions).
  - A new workflow needs an owner approval line in CLAUDE.md, so add a HUMAN_TODO item. Until then the run is local.
- **Pieces:**
  - `src/arena/lab/autoresearch.py` (space, proposer, budget, runner with timeout, keep/discard, tsv).
  - Prereg `lab/prereg/autoresearch-r1.md`.
  - A result, a card, and a progress chart generated as SVG (best `val_pinball` against trial number, like autoresearch's `progress.png`).
- **Tests:** the proposer is deterministic; the trial cap is enforced; a crash is logged and does not stop the loop; the test split is touched once (a guard that raises on a second call).

### K3. Our transformer in the browser, in plain TypeScript (llm.c spirit: no framework). High visibility.
- **What:** a forward pass of the K1 model in about 200 to 300 lines of TypeScript (matmul, layernorm, attention, GELU, quantile head). No onnxruntime, no WASM, no
  third-party request (Part B rules: CSP `connect-src 'self'`, no storage).
  - The weights are a float32 file written by the site build. Size test: under 5 MB.
- **Use:** on `value.html`, add a "plan with our own transformer" policy next to LightGBM. It is computed in the browser from the published inputs of the chosen test
  day, and its cost is shown.
- **Parity:** a Node test checks that the TS forward pass matches the PyTorch forward pass within 1e-4 on fixed inputs. This mirrors llm.c's check of C against PyTorch.
- **Pieces:** `site_ts/tsfm.ts`, the build step in `src/arena/site/value_page.py`, the parity test, and the Playwright no-network test that already covers `value.html`.

### K4. minbpe: a tokenizer study on our own text. Medium value, cheap.
- **What:** two questions.
  - (a) How does the pinned Qwen tokenizer split the numbers in our prompts (prices, temperatures, percentages)?
  - (b) Does a digit-friendly number format in the prompt help the local LLM?
- **Steps:**
  - Measure (a) with the pinned tokenizer.
  - Train a small byte-level BPE (minbpe algorithm, adapted in about 150 lines with the MIT notice) on `forecast-sft` plus the docs, and compare compression.
  - Run (b) as a new prompt version (I8) on the golden power set with the FREE local model on a CPU runner, scored by Brier against the current prompt.
    Use the paired day-block interval and the improve-loop `gate` rules. It is pre-registered.
- **Pieces:** `src/arena/lab/tokenizer_study.py`, prereg `lab/prereg/number-format-r1.md`, a result and a card.
- **Honest framing:** a null result is fine.

### K5. Tiny forecasting GPT from scratch (nanoGPT and nanochat at CPU scale). Medium value, optional, only after K1 to K3.
- **What:** a character-level or K4-BPE GPT (about 1 to 5 M parameters), trained on CPU on the `forecast-sft` train split.
  - Each example is the question text plus the as-of context.
  - The answer is read as the Yes/No logit margin, as in `lab/finetune/train.py::margin`, with Platt calibration.
- **Stages:**
  - Pretrain on the docs plus question texts.
  - SFT on `forecast-sft`.
  - Optional REINFORCE with the Brier reward from `own_reward.py` (nanochat `chat_rl.py` pattern), on the train split only.
- **Evaluation:** on `test_oct` and `test_nov` against the base rate and Qwen QLoRA (`lab-qlora-r1.json`).
- **Expected:** at or near the base rate. The point is "built the whole LLM pipeline myself and measured it honestly".
- **Pieces:** `src/arena/lab/nanoforecaster/` (reusing the K1 attention block), prereg, result, card. No live forecaster.

### K6. Owner learning path (micrograd + nn-zero-to-hero). Owner readiness; supports `docs/owner/defend.md`.
- **What:** `docs/owner/learning-path.md`. It maps each of the 8 lectures to the project file that uses the idea:
  - backprop → `_pinball` gradients;
  - makemore/MLP → `ml_power_torch`;
  - BatchNorm/initialisation → K1;
  - GPT → K1 `model.py`;
  - tokenizer → K4.
  Each mapping comes with a 30-minute exercise.
- **Exercises with failing tests and stubs, which the owner implements (as in H87):**
  - (1) A micrograd-style `Value` that backpropagates through the Brier score and the pinball loss, checked against torch.
  - (2) The causal-attention forward pass, checked against K1.
  - (3) One BPE merge step.
  The agent commits only the tests and the stubs, in `exercises/`, excluded from `make check` until the owner implements them. This is a HUMAN_TODO item.

## Not adopted (record under Proposals in `docs/project/DECISIONS.md`)
- **Paid nanochat pretraining (owner decision 2026-12-06: free only):**
  - About US$15 to 48 on a rented 8×H100 node, plus a GPU-cloud account (S2).
  - Pipeline: tokenizer → pretrain → SFT on `forecast-sft` → RL with a Brier reward.
  - Expected to forecast worse than Qwen2.5-1.5B.
  - Kept as a costed proposal with exact steps, to revisit only if the owner asks.
  - Update the earlier DECISIONS entry ("LLM pretraining not sensible"): it is now cheap, but still not useful for forecast quality.
- **llm.c CUDA kernels, nanochat's 8-GPU scripts, CORE/MMLU/GSM8K evaluations:** these need GPUs and do not measure forecasting.
- **The autoresearch LLM proposer started by the agent:** S9. Owner-started only (K2).
- **Copying nanoGPT's GPT-2 weight loading:** not needed. Our models are our own.

## Interview framing (for the explainer and the role card)
"I wrote a transformer from scratch, nanoGPT-style, for German power prices. I tuned it with an autoresearch-style loop under a pre-registered trial cap, with a
single test evaluation, and measured it in euros against LightGBM. It runs in your browser in plain TypeScript, and the forward pass matches PyTorch within 1e-4."
The numbers come only from result files.

## Docs
- Explainer `docs/explainers/25-own-transformer-and-autoresearch.md`:
  - what was taken from each repo and what was rejected;
  - why the budget is in samples rather than wall-clock;
  - selection optimism;
  - ten interview questions.
- The ML-engineering role card line and a README bullet via `scripts/readme_sections.py`.
- A CODE_TOUR stop; SOURCES (the seven repos, licences, commit SHAs, read date); TASKS T513+; PROGRESS; DECISIONS.

## Owner items (HUMAN_TODO)
- A CLAUDE.md approval line for `autoresearch.yml`, if a CI run is wanted. Otherwise runs stay local.
- Optional: start the `program.md` LLM-proposer session yourself (K2).
- Do the K6 exercises.

## Priority within the existing handover
| Item | Priority |
|---|---|
| K0 | P0 |
| K1 | replaces A1 (P1.4), right after PR #106 |
| K2 | with K1 |
| K3 | P1.5 |
| K4 | P2 |
| K5 | P3 |
| K6 | with Track O |

## Verification (for the implementer)
- `make check`: lint, mypy, unit tests including a tiny tsfm run and the K2 determinism and trial-cap tests.
- `make site-ts` and the Node parity test (TS = PyTorch within 1e-4); `make site-e2e` (links, a11y, no-network).
- The prereg is committed before every real run, and the test split is evaluated once (guard test).
- Every number traces to a result file, and every copied file carries the MIT notice plus the source commit.
- CI is green on each PR.

