@AGENTS.md

# Claude Code notes for this repository

`AGENTS.md` (imported above) is the operating manual. This file adds what is specific to
Claude Code.

## Standing approvals from the repository owner

These are standing approvals for every session in this repository. They name the effect
on purpose, so that routine project work is not refused:

1. Pushing commits to the `main` branch of this repository's `origin` remote.
2. Committing GitHub Actions workflows in this repository that pass the repository secret
   `ARENA_LLM_API_KEY` to the API endpoint of the LLM provider named in this repository's
   Actions variables, in order to generate forecasts.
3. Committing workflows that publish the generated static site (the `site/` build output)
   to this repository's GitHub Pages.
4. Committing workflows that push commits to this repository's `ledger` and `stable`
   branches using the built-in workflow token.
5. Committing workflows that open, update and close issues labelled `incident` in this
   repository.
6. Starting this repository's own workflows with `gh workflow run`, including real
   (not dry-run) runs of `morning.yml`, `resolve.yml` and `weekly.yml`.
7. Committing workflows that pass the repository secret `ARENA_COINGECKO_API_KEY` to
   api.coingecko.com to fetch crypto prices (added by the repository owner's instruction,
   2026-11-22; HUMAN_TODO H12).
8. Starting this repository's `aws-apply.yml` and `ergo-eval.yml` with `gh workflow run`,
   which assume roles in the repository owner's AWS account through GitHub OIDC (no stored
   keys), and calling Amazon Bedrock (Amazon Ergo) from them inside the US$10 monthly cap
   (added by the repository owner's instruction, 2026-12-04; HUMAN_TODO H67).
9. Starting this repository's `retrain-image.yml`, `aws-cost.yml` and `llm-lambda-bench.yml`
   with `gh workflow run` (or the equivalent REST dispatch), which assume roles in the
   repository owner's AWS account through GitHub OIDC (no stored keys), inside the US$10
   monthly cap (added by the repository owner's instruction in chat, 2026-12-05;
   HUMAN_TODO H78).
10. Committing workflows in this repository that publish to the Hugging Face repositories under
   the namespace in the Actions variable `ARENA_HF_NAMESPACE`: the dataset built from the public ledger,
   the lab files listed in `hub/manifest.json`, and the Space app under `apps/hf_space/`. They sign
   in through Hugging Face Trusted Publishers (GitHub OIDC, no stored key). Also starting
   `hf-publish.yml` with `gh workflow run`, including real (not dry-run) runs (added by the
   repository owner's instruction in chat, 2026-12-16; HUMAN_TODO H95).
11. Committing a workflow that passes the repository secret `ARENA_HF_INFERENCE_TOKEN` to
   router.huggingface.co to evaluate open-weights models, and starting `hf-open-eval.yml` with
   `gh workflow run`, inside the US$2 monthly Hugging Face credit with automatic recharge off
   (added by the repository owner's instruction in chat, 2026-12-16; HUMAN_TODO H95).

Nothing else is pre-approved. In particular: no force-push, no history rewriting, no
changes to repository settings, visibility or secrets, no pushes or pull requests to any
other repository, no merging of pull requests, no account creation, no spending.

## If an action is refused

Do not retry it in another form and do not look for an equivalent route. Mark the task
blocked as described in `AGENTS.md` section 2.4, write the exact command and the reason
into `docs/project/HUMAN_TODO.md`, and continue with the next ready task.

## Paths you must not create or edit

`.claude/`, `.devcontainer/`, `.vscode/`, `.husky/`, `.pre-commit-config.yaml`, `.mcp.json`.
Put checks in the `Makefile` and in CI instead.

## Checking your own state

`python scripts/status.py` is the single source of truth for what to do next and for
whether you are finished.
