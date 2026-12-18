"""The deploy role can create everything the main stack defines (found on the first real apply)."""

import re
from pathlib import Path

INFRA = Path(__file__).resolve().parents[2] / "infra" / "aws"
BOOT = (INFRA / "bootstrap" / "main.tf").read_text("utf-8")


def test_stack_with_log_groups_can_list_them() -> None:
    """The provider reads a log group with logs:DescribeLogGroups, which takes no resource name."""
    groups = [
        f.name
        for f in INFRA.glob("*.tf")
        if 'resource "aws_cloudwatch_log_group"' in f.read_text("utf-8")
    ]
    assert groups, "the stack defines log groups"
    block = BOOT.split('sid       = "LogsList"')[1].split("}")[0]
    assert '"logs:DescribeLogGroups"' in block and 'resources = ["*"]' in block


#: The container API's log group (main.tf, `enable_container_api`, off) predates the scoping of
#: log groups to `/aws/*/<prefix>-*`; before that switch is turned on, rename it or widen the rule.
KNOWN_OUTSIDE = {"/ecs/${var.name_prefix}-api"}


def test_log_group_names_stay_inside_the_scoped_pattern() -> None:
    """Names must match `/aws/*/<prefix>-*`, the only log groups the deploy role may write."""
    rx = r'aws_cloudwatch_log_group" "\w+" \{[^}]*?name\s+= "([^"]+)"'
    for f in INFRA.glob("*.tf"):
        for name in re.findall(rx, f.read_text("utf-8")):
            if name not in KNOWN_OUTSIDE:
                assert re.fullmatch(r"/aws/[^/]+/\$\{var\.name_prefix\}-.+", name), (f.name, name)


def test_old_state_versions_expire_but_the_current_one_never_does() -> None:
    """T483: noncurrent state versions expire after 90 days (versioning stays on)."""
    block = BOOT.split('resource "aws_s3_bucket_lifecycle_configuration" "state"')[1].split(
        "\n}\n"
    )[0]
    assert "noncurrent_days = 90" in block and "expiration {" not in block.replace(
        "noncurrent_version_expiration {", ""
    )
    assert "depends_on = [aws_s3_bucket_versioning.state]" in block


def test_budget_action_can_lock_the_lambda_roles_but_only_named_ones() -> None:
    """T483b: the deny-all also reaches `<prefix>-app-*` roles named in a variable."""
    variables = (INFRA / "bootstrap" / "variables.tf").read_text("utf-8")
    block = variables.split('variable "budget_extra_denied_roles"')[1].split("\n}\n")[0]
    assert "default     = []" in block and 'startswith(r, "${var.name_prefix}-app-")' in block
    assert "var.budget_extra_denied_roles" in BOOT.split('resource "aws_budgets_budget_action"')[1]
    policy = BOOT.split('data "aws_iam_policy_document" "budget_action"')[1].split("\n}\n")[0]
    assert "for r in var.budget_extra_denied_roles" in policy
    assert "values   = [aws_iam_policy.deny_all.arn]" in policy
