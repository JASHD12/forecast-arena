"""The "Cloud (AWS)" page: an inventory read from the Terraform files and workflows (T489).

Every count and default on the page is parsed from `infra/aws/` and `.github/workflows/` by code
(I5). Nothing here says what is deployed: the page states what the code defines and what its
switches default to; the deployed state is the owner's `aws-apply` run.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]

_RES = re.compile(r'^resource\s+"([a-z0-9_]+)"\s+"([^"]+)"', re.M)
_VAR = re.compile(r'variable\s+"([a-z_0-9]+)"\s*\{(.*?)\n\}', re.S)
_DEFAULT = re.compile(r"^\s*default\s*=\s*(.+?)\s*$", re.M)

#: Terraform type prefix -> the service a reader knows it by.
SERVICES: tuple[tuple[str, str], ...] = (
    ("aws_lambda", "Lambda"),
    ("aws_apigatewayv2", "API Gateway"),
    ("aws_dynamodb", "DynamoDB"),
    ("aws_bedrock", "Bedrock"),
    ("aws_s3", "S3"),
    ("aws_cloudfront", "CloudFront"),
    ("aws_ecr", "ECR"),
    ("aws_ecs", "ECS"),
    ("aws_lb", "Load balancer"),
    ("aws_cloudwatch", "CloudWatch"),
    ("aws_scheduler", "EventBridge Scheduler"),
    ("aws_budgets", "Budgets"),
    ("aws_iam", "IAM"),
    ("aws_security_group", "VPC security groups"),
)

#: The switches a reader wants to see, with one typed explanation each (no figures in them).
SWITCHES = {
    "enable_ask_api": "Opt-in answer API (Lambda, HTTP API, counter table, guardrail).",
    "enable_watchdog": "Hourly Lambda that reports the age of the published site (alarm: 30 h).",
    "enable_retrain": "Monthly retrain of the power model on Fargate Spot (registry entry only).",
    "enable_llm_lambda": "Our own open model (llama.cpp) in an arm64 Lambda container; benchmark only.",
    "enable_lake": "Parquet data lake, Glue catalog and Athena (10 MiB scan limit).",
    "enable_pipeline": "Shadow day as a Step Functions state machine (retries, failure alarm).",
    "enable_shadow": "Shadow runner that replays the classical model from a baked ledger copy.",
    "enable_container_api": "Container API on ECS behind a load balancer.",
}
LIMITS = {
    "ask_daily_call_limit": "Model calls per UTC day",
    "ask_monthly_usd_limit": "Own spend meter per month (US$)",
}
WORKFLOWS = {
    "aws-plan.yml": "Plans the stack on every pull request (no apply).",
    "aws-apply.yml": "Applies the stack after a manual approval, with keyless GitHub OIDC.",
    "aws-mirror.yml": "Copies the built site to S3 and invalidates CloudFront.",
    "ergo-eval.yml": "Runs a pre-registered Bedrock evaluation under a monthly cap.",
    "shadow-image.yml": "Builds the shadow runner image.",
}


def _service(rtype: str) -> str:
    for prefix, name in SERVICES:
        if rtype.startswith(prefix):
            return name
    return "Other"


def _inventory(folder: Path) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for tf in sorted(folder.glob("*.tf")):
        out += [(tf.name, t, n) for t, n in _RES.findall(tf.read_text(encoding="utf-8"))]
    return out


def _defaults(folder: Path) -> dict[str, str]:
    text = (folder / "variables.tf").read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for name, body in _VAR.findall(text):
        m = _DEFAULT.search(body)
        if m:
            out[name] = m.group(1).strip().strip('"')
    return out


def _latest_cost(root: Path) -> dict[str, Any] | None:
    """The newest `evals/results/aws-cost-*.json`, or None."""
    files = sorted((root / "evals" / "results").glob("aws-cost-*.json"))
    if not files:
        return None
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    return data if data.get("kind") == "aws-cost" else None


def load_page(root: Path = ROOT) -> dict[str, Any] | None:
    """The page data, or None when the repository has no `infra/aws` folder."""
    infra = root / "infra" / "aws"
    if not (infra / "variables.tf").is_file():
        return None
    main = _inventory(infra)
    boot = _inventory(infra / "bootstrap") if (infra / "bootstrap").is_dir() else []
    by_service: dict[str, int] = {}
    for _f, t, _n in main:
        by_service[_service(t)] = by_service.get(_service(t), 0) + 1
    defaults = _defaults(infra)
    wf_dir = root / ".github" / "workflows"
    return {
        "n_main": len(main),
        "n_boot": len(boot),
        "n_files": len({f for f, _t, _n in main}),
        "services": sorted(by_service.items(), key=lambda kv: (-kv[1], kv[0])),
        "region": defaults.get("region", ""),
        "switches": [(k, v, defaults.get(k, "")) for k, v in SWITCHES.items() if k in defaults],
        "limits": [(v, defaults[k]) for k, v in LIMITS.items() if k in defaults],
        "workflows": [(k, v) for k, v in WORKFLOWS.items() if (wf_dir / k).is_file()],
        "model": defaults.get("ask_model_id", ""),
        "cost": _latest_cost(root),
    }
