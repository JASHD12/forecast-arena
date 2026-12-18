# Hand-off brief: LiteRT-LM lab arm (Qwen4-35B-A3B on Google Colab), T487

Written 2026-12-04 for the next coding agent (owner request). Task T487 in `docs/project/TASKS.md`
(Part 8), owner item H75 in `docs/project/HUMAN_TODO.md`. Nothing here is built yet.

## 0. Read first
`AGENTS.md` in full, `CLAUDE.md` (approvals 1 to 8; nothing else is pre-approved; no spending), `docs/project/PROGRESS.md`, `python scripts/status.py`. Then read `docs/project/handoff/inference-engines.md` (T477 to T479b). This arm extends T478 and T479 and must not start before them. Use `.venv/bin/python`. For GitHub, use `gh api` REST only. Never merge.

## 1. Goal and scope (owner decisions, 2026-12-04)
- Add LiteRT-LM running `litert-community/Qwen4-35B-A3B` as **one more arm of the serving lab (serving-r2)**. It is a lab arm only. It never serves the live record (I4, I8), and live forecasters stay on llama.cpp.
- The owner has no 36 GB Mac or 24 GB GPU and will use **Google Colab**. The owner runs the notebook; the agent never pays for or signs up to anything (S1, S2).

## 2. Facts checked 2026-12-04 (copy into SOURCES; re-read the pages before coding, AGENTS 2.2b)
- Model card https://huggingface.co/litert-community/Qwen4-35B-A3B: Apache-2.0, one file `qwen4-35b-a3b.litertlm`, text and image input, context 256K by default and up to 1M. **Minimums: Mac 36 GB+, Linux/Windows GPU 24 GB+ VRAM, CPU-only 32 GB+ RAM.** File size, quantisation and speed figures are not stated. `--backend=gpu` means Metal or WebGPU; the NVIDIA path is TensorRT-RTX (`--backend=npu`, Windows/Linux). Flags: `--thinking`, `--max-num-tokens`.
- Blog https://huggingface.co/blog/litert-community/qwen4-in-litertlm (dated 2026-12-04): `litert-lm serve` gives OpenAI-compatible `/v1/chat/completions` at `http://localhost:9379/v1`, model id `qwen4-35b-a3b`. No benchmark numbers.
- LiteRT-LM https://github.com/google-ai-edge/LiteRT-LM: Apache-2.0, v0.20.0 (the last release with Python 3.10). CLI install `uv tool install litert-lm` or `pip install litert-lm`; the model page uses `litert-lm-nightly`.
- Python API https://developers.google.com/edge/litert-lm/python: `pip install litert-lm-api`, `import litert_lm`, `litert_lm.Engine(path, backend=litert_lm.Backend.CPU()|GPU())`, `engine.create_conversation(...)`, `conversation.send_message(...)`. **No seed, sampling or JSON/grammar option is documented.** The overview says Linux supports CPU and GPU, but the Linux GPU API and headless use are not stated.
- TensorRT-RTX https://docs.nvidia.com/deeplearning/tensorrt-rtx/latest/installing-tensorrt-rtx/prerequisites.html: it lists RTX 2000 to 5000-series and DGX/RTX Spark only. **T4, L4 and A100 (Colab GPUs) are not listed.**
- Colab FAQ https://research.google.com/colaboratory/faq.html: no GPU model or RAM figure per tier, only a "standard" (free) versus "high memory" (paid) profile. The pricing table did not render. **Do not state Colab RAM or GPU numbers from memory**; measure them in the notebook.
- Consequence: free Colab very likely fails the minimums. The realistic path is **CPU-only on a paid high-memory runtime with 32 GB+**. Colab GPUs are "not documented: try once and record". GitHub runners (16 GB) cannot run it at all.

## 3. Work (one branch from `main`, one PR)
1. **DECISIONS entry.** It is a lab arm, never live. Determinism and JSON output are not documented, so it is scored on parse rate and on agreement between two repeats, not assumed deterministic. Contamination: Qwen4's training cutoff is unknown, so the Brier guard uses only questions resolved after 2026-12-04 (I3). Say that the Colab tier is chosen by the owner.
2. **Backend `litertlm` in `ServingBackend`** (built in T478 from `src/arena/llm/vllm_server.py`: `command`, `executable`, `health_ok`, `VllmServer`, `argv_flags`). Argv: `litert-lm serve` plus model and backend. Health poll on `/v1/models`, falling back to a minimal chat call if that path is not documented. Requests go through `OpenAICompatibleLLM` (`src/arena/llm/openai_compatible.py`; raise its 60 s timeout for CPU). Answers use the existing SPEC 9.2 parser. A parse failure is counted, never filled in (I6). Measure with `src/arena/lab/vllm_bench.py` (`measure`, `CountingClient`, `build`, `verdicts`) through `arena lab serve-bench --backend litertlm` (from T478; the existing command is `arena lab vllm-bench` in `src/arena/cli/lab_cmds.py`). Tests use a fake process and a fake `post`. There is no `litert_lm` import in `make check`. Update `tests/fixtures/lab_commands_snapshot.json` if a command or option changes.
3. **Pre-registration:** arm `litertlm-qwen4-35b-a3b` in `lab/prereg/serving-r2.md`, committed **before any run**. It uses the same 24 questions and answer contract as vllm-serving-r1. H-LR1: parse rate ≥ 90%. H-LR2: two repeats agree (|Δp| ≤ 0.02) on ≥ 90% of questions. Report latency and cold start (no threshold). Brier guard on post-release questions only. Record hardware (RAM, GPU, Colab tier) in the result.
4. **Notebook `lab/notebooks/litertlm_qwen4_colab.ipynb`.** Cell 1 is a free preflight: read `/proc/meminfo`, `nvidia-smi` and free disk, and call a unit-tested pure function `not_runnable(ram_gb, vram_gb)` (in a small module, e.g. `src/arena/lab/litertlm_preflight.py`) that applies the model-card minimums. If it is not runnable, write `{"status": "not_runnable", ...}` and stop. Cell 2 pins the CLI version from SOURCES and downloads the model at a pinned HF revision. Cell 3 runs `serve --backend=cpu`, then one recorded `--backend=gpu` attempt (outcome or the exact error). Cell 4 runs the 24 questions twice and writes `evals/results/lab-serving-r2-litertlm.json`.
5. **Docs:** a row in the card `docs/lab/serving-r2.md` (generated by code), a LiteRT-LM paragraph in explainer 17, a PROGRESS line, and a tick on T487 only when its "Done when" checks have run.

## 4. Not doing
No live forecaster. No GitHub workflow for this model. No Colab payment or sign-up by the agent. No smaller model reported as this one. No numbers that were not measured (I5).

## 5. Owner item H75
1. Open the notebook in Colab (link from the GitHub file).
2. Run Cell 1 on the free runtime.
3. If it says not runnable, either commit or send the JSON (the task closes with that finding), or choose a paid high-memory runtime and run all cells.
4. Send back the result file.

## 6. Verification
- `make check` is green: backend fakes, the preflight unit tests, the snapshot, ruff and mypy.
- `git log` shows the prereg commit before any result file.
- The result validates with the serve-bench code, and the card is regenerated.

## 7. Do this first: the failing `aws-plan.yml` runs (T488)
- **Symptom.** Every push to `main` and to the `claude/*` branches records a failed run named `.github/workflows/aws-plan.yml` (the path instead of the name, event `push`, about 0 s). Examples on 2026-12-04: runs 47384281998 (83ecfef, merge of #98), 47377971704 (a2bf430, merge of #97), 47372682966 (f8b4a84). `ci` and `promote` are green.
- **Root cause.** In `.github/workflows/aws-plan.yml`, the step "Plan (no apply)" has a bare `env:` line with nothing under it, so `env` is null instead of a mapping. GitHub rejects the whole file and records an invalid workflow as a failed run on every push, even though it only triggers on `pull_request`. Commit 032aad4 removed the entries but left the key.
- **Fix (one small PR, no deps):**
  1. Delete that `env:` line.
  2. Add `tests/unit/test_workflow_syntax.py` over every file in `.github/workflows/`. Every job has `runs-on` (or `uses`) and `steps`. Every job or step `env`, `with` and `permissions`, when present, is a mapping (not None).
  3. Run `make check`, push, then confirm that the next push to `main` creates no `aws-plan.yml` failure:
     `gh api "repos/JASHD12/forecast-arena/actions/runs?branch=main&per_page=10" --jq '.workflow_runs[]|[.path,.conclusion]|@tsv'`
  4. Adding actionlint is a new tool, so it goes under "Proposals" in DECISIONS, not into CI.
- Also check `ci` #382 on `main` (83ecfef, merge of #98), which was still running when this was written (AGENTS 2.1 step 6).
