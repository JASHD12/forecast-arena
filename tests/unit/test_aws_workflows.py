"""T461: the AWS workflows are keyless and manual where they spend or change anything.

No long-lived AWS key may appear (OIDC only), `aws-apply` and `ergo-eval` run only by hand and
only in the GitHub environment `aws`, `aws-plan` never applies, and every AWS job is skipped
until the owner has set its repository variable.
"""

from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
WF = REPO / ".github" / "workflows"


def _load(name):
    text = (WF / name).read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    doc["_on"] = doc.get("on", doc.get(True))
    return text, doc


def test_no_aws_access_keys_anywhere():
    for name in ("aws-plan.yml", "aws-apply.yml", "ergo-eval.yml"):
        text, doc = _load(name)
        assert "secrets.AWS" not in text and "AWS_ACCESS_KEY_ID" not in text, name
        assert doc["permissions"]["id-token"] == "write", name
        assert doc["permissions"]["contents"] == "read", name
        assert "aws-actions/configure-aws-credentials@" in text and "role-to-assume" in text, name


def test_apply_and_eval_are_manual_and_in_the_aws_environment():
    for name in ("aws-apply.yml", "ergo-eval.yml"):
        _, doc = _load(name)
        assert list(doc["_on"]) == ["workflow_dispatch"], name
        (job,) = doc["jobs"].values()
        assert job["environment"] == "aws", name
        assert "vars.AWS_ROLE" in job["if"], name  # skipped until the owner sets the variable


def test_plan_never_applies_and_only_reads_pull_requests():
    text, doc = _load("aws-plan.yml")
    assert list(doc["_on"]) == ["pull_request"]
    assert "terraform apply" not in text and "AWS_ROLE_PLAN" in text


def test_ergo_eval_has_a_token_cap_and_whitelisted_variants():
    text, doc = _load("ergo-eval.yml")
    assert "--max-tokens" in text and "refused: unknown variant" in text
    assert doc["jobs"]["eval"]["env"]["ARENA_LLM_PROVIDER"] == "bedrock"
    assert "ARENA_LLM_API_KEY" not in text


def test_bootstrap_roles_are_scoped_to_this_repository_and_never_a_wildcard_subject():
    tf = (WF.parents[1] / "infra" / "aws" / "bootstrap" / "main.tf").read_text(encoding="utf-8")
    assert "token.actions.githubusercontent.com:sub" in tf
    assert 'values   = ["repo:${local.repo}:environment:aws"]' in tf
    assert "var.github_subject_prefix" in tf  # immutable claims: owner@id/name@id
    assert "var.github_repository" not in tf
    assert "repo:*" not in tf and ':sub", values = ["*"' not in tf
    assert "aws_budgets_budget_action" in tf and "deny_all" in tf


def test_ask_api_is_eu_only_and_cannot_be_enabled_without_an_eu_profile_and_prices():
    root = WF.parents[1] / "infra" / "aws"
    variables = (root / "variables.tf").read_text(encoding="utf-8")
    ask = (root / "ask_api.tf").read_text(encoding="utf-8")
    assert 'startswith(var.ask_model_id, "eu.")' in variables
    assert "global." not in ask and "us." not in ask.replace("aws_", "").replace("status", "")
    assert "inference-profile/${var.ask_model_id}" in ask and "arn:aws:bedrock:eu-*" in ask
    assert "precondition" in ask and "MODEL_PRICE_IN_USD_PER_M" in ask


def test_site_mirror_keeps_no_logs_and_old_versions_expire():
    tf = (WF.parents[1] / "infra" / "aws" / "main.tf").read_text(encoding="utf-8")
    assert "logging_config" not in tf.replace("`logging_config`", "")
    assert "noncurrent_version_expiration" in tf and 'price_class         = "PriceClass_100"' in tf


def test_mirror_is_keyless_follows_the_site_workflows_and_skips_without_variables():
    text, doc = _load("aws-mirror.yml")
    assert "secrets.AWS" not in text and "AWS_ACCESS_KEY_ID" not in text
    assert doc["permissions"] == {"id-token": "write", "contents": "read", "actions": "read"}
    assert doc["_on"]["workflow_run"]["workflows"] == ["morning", "evening", "resolve"]
    job = doc["jobs"]["mirror"]
    assert job["environment"] == "aws"
    assert "vars.AWS_ROLE_DEPLOY" in job["if"] and "vars.AWS_SITE_BUCKET" in job["if"]
    assert "conclusion == 'success'" in job["if"]
    assert "publish-s3" in text and "create-invalidation" in text


def test_apply_passes_only_eu_model_inputs_to_the_ask_api():
    text, _ = _load("aws-apply.yml")
    assert "TF_VAR_ask_model_id" in text and "eu.*" in text


def test_default_vpc_is_only_read_when_the_container_api_is_on():
    """The deploy role has no EC2 rights, so the default apply must not read the VPC."""
    tf = (WF.parents[1] / "infra" / "aws" / "main.tf").read_text(encoding="utf-8")
    for kind in ("aws_vpc", "aws_subnets"):
        block = tf.split(f'data "{kind}" "default" {{', 1)[1].split("\n}\n", 1)[0]
        assert "count" in block and "var.enable_container_api" in block, kind
    assert "data.aws_vpc.default.id" not in tf
    assert "data.aws_subnets.default.ids" not in tf


def test_main_stack_has_no_budget_and_the_deploy_role_cannot_write_budgets():
    """The cost cap is the bootstrap's hard-cap budget; the deploy role never modifies budgets."""
    root = WF.parents[1] / "infra" / "aws"
    main_tf = (root / "main.tf").read_text(encoding="utf-8")
    assert 'resource "aws_budgets_budget"' not in main_tf
    boot = (root / "bootstrap" / "main.tf").read_text(encoding="utf-8")
    deploy = boot.split('data "aws_iam_policy_document" "deploy"', 1)[1].split("\n}\n", 1)[0]
    assert "budgets:ModifyBudget" not in deploy and "budgets:*" not in deploy
    assert 'resource "aws_budgets_budget" "hard_cap"' in boot


def test_langsmith_export_is_manual_dry_by_default_and_never_prints_the_key():
    text, doc = _load("langsmith-export.yml")
    inputs = doc[True]["workflow_dispatch"]["inputs"]
    assert list(doc[True]) == ["workflow_dispatch"] and inputs["dry_run"]["default"] is True
    assert doc["permissions"] == {"contents": "read"}
    step = next(
        s for s in doc["jobs"]["export"]["steps"] if s.get("name") == "Export the day's spans"
    )
    assert step["env"]["LANGSMITH_API_KEY"] == "${{ secrets.ARENA_LANGSMITH_API_KEY }}"
    assert "echo $LANGSMITH" not in text and "refused: bad day" in step["run"]
    assert "aws-actions" not in text and "id-token" not in text


def test_ergo_eval_batch_smoke_is_opt_in_keyless_and_derives_names_from_the_account():
    text, doc = _load("ergo-eval.yml")
    inputs = doc[True]["workflow_dispatch"]["inputs"]
    assert inputs["batch_smoke"]["default"] is False
    steps = {s.get("name", ""): s for s in doc["jobs"]["eval"]["steps"]}
    smoke = next(s for n, s in steps.items() if n.startswith("Batch smoke"))
    assert smoke["if"] == "${{ inputs.batch_smoke }}"
    assert "arena lab ergo-batch" in smoke["run"] and "forecast-arena-bedrock-batch" in smoke["run"]
    assert "refused: batch_records must be a number" in smoke["run"]
    assert steps["Run the evaluation"]["if"] == "${{ !inputs.batch_smoke }}"
    assert "ARENA_LLM_API_KEY" not in text


def test_shadow_image_is_manual_keyless_and_bakes_a_gitless_ledger_copy():
    text, doc = _load("shadow-image.yml")
    assert list(doc["_on"]) == ["workflow_dispatch"]
    job = doc["jobs"]["build"]
    assert job["environment"] == "aws"
    assert "secrets.AWS" not in text and "AWS_ACCESS_KEY_ID" not in text
    assert doc["permissions"] == {"id-token": "write", "contents": "read"}
    assert "role-to-assume" in text and "ref: ledger" in text
    assert "rm -rf shadow-ledger/.git" in text
    assert "forecast-arena-shadow" in text and "provenance=false" in text
    assert "terraform" not in text and "git push" not in text  # only builds an image
    dockerfile = (WF.parents[1] / "Dockerfile.shadow").read_text(encoding="utf-8")
    assert "arena.ops.shadow_run.handler" in dockerfile and "shadow-ledger/" in dockerfile


def test_bedrock_role_lists_exactly_the_registered_models() -> None:
    """T465b: the keyless Bedrock role may invoke Ergo and Claude Haiku 5.5 (EU profile) only."""
    tf = (REPO / "infra" / "aws" / "bootstrap" / "main.tf").read_text(encoding="utf-8")
    assert "inference-profile/eu.anthropic.claude-haiku-5-5" in tf
    assert "foundation-model/anthropic.claude-haiku-5-5" in tf
    assert "InvokeListedModelsOnly" in tf
    block = tf[tf.index('sid = "InvokeListedModelsOnly"') :]
    block = block[: block.index("statement")] if "statement" in block else block
    assert '"*"' not in block.split("resources")[1].split("\n")[0]


def test_haiku_bedrock_price_row_and_registration_exist() -> None:
    from arena.site.llm_obs import price_for

    assert price_for("bedrock", "eu.anthropic.claude-haiku-5-5") == (0.10, 0.50)
    prereg = (REPO / "lab" / "prereg" / "haiku-bedrock-r1.md").read_text(encoding="utf-8")
    assert "before any call" in prereg and "H-HB1" in prereg and "after 2026-06-30" in prereg
