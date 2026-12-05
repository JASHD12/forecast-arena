# One-time bootstrap of the AWS side of Forecast Arena (T460). The owner runs `terraform apply` here
# once with their own credentials (docs/project/HUMAN_TODO.md H66); after that the GitHub workflows
# use the three roles below through OIDC, with no long-lived access key anywhere.
#
# Creates: the Terraform state bucket, the GitHub OIDC provider, three roles (plan, deploy, bedrock),
# a service role for Bedrock batch jobs, and the hard cost cap: a budget whose 100 percent action
# attaches a deny-all policy to the deploy and Bedrock roles.

data "aws_caller_identity" "current" {}

locals {
  account      = data.aws_caller_identity.current.account_id
  repo         = var.github_subject_prefix
  state_bucket = "${var.name_prefix}-tfstate-${local.account}"
  batch_bucket = "${var.name_prefix}-batch-${local.account}"
  # Ergo is served through an inference profile; in-Region inference is not supported (model card,
  # read 2026-12-03). The global profile routes to any commercial Region.
  ergo_profile_arns = [
    "arn:aws:bedrock:*:${local.account}:inference-profile/global.amazon.ergo-1.0",
    "arn:aws:bedrock:*:${local.account}:inference-profile/us.amazon.ergo-1.0",
  ]
  ergo_model_arns = ["arn:aws:bedrock:*::foundation-model/amazon.ergo-1.0"]
  # T465b: Claude Haiku 5.5 through the EU geo profile (callable from eu-north-1, routes inside the EU;
  # in-Region invocation is not supported there; Bedrock model card read 2026-12-04, docs/SOURCES.md).
  haiku_profile_arns = ["arn:aws:bedrock:*:${local.account}:inference-profile/eu.anthropic.claude-haiku-5-5"]
  haiku_model_arns   = ["arn:aws:bedrock:*::foundation-model/anthropic.claude-haiku-5-5"]
}

# ---- Terraform state ---------------------------------------------------------------------------

resource "aws_s3_bucket" "state" {
  bucket = local.state_bucket
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id

  versioning_configuration {
    status = "Enabled"
  }
}

# Old versions of the state file are kept for 90 days, then expire (T483); the current version never does.
resource "aws_s3_bucket_lifecycle_configuration" "state" {
  bucket = aws_s3_bucket.state.id

  rule {
    id     = "expire-old-state-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }

  depends_on = [aws_s3_bucket_versioning.state]
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Input and output files of Bedrock batch inference jobs (Ergo replay, lab only).
resource "aws_s3_bucket" "batch" {
  bucket = local.batch_bucket
}

resource "aws_s3_bucket_public_access_block" "batch" {
  bucket                  = aws_s3_bucket.batch.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "batch" {
  bucket = aws_s3_bucket.batch.id

  rule {
    id     = "expire"
    status = "Enabled"

    filter {}

    expiration {
      days = 14
    }
  }
}

# ---- GitHub OIDC -------------------------------------------------------------------------------

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

# Trust: only workflows of this repository, only these subjects. No wildcard on the repository.
data "aws_iam_policy_document" "trust_plan" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    # Pull requests (plan only) and main.
    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${local.repo}:pull_request", "repo:${local.repo}:ref:refs/heads/main"]
    }
  }
}

data "aws_iam_policy_document" "trust_deploy" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    # Jobs of the GitHub environment `aws` (manual approval and branch rules live there).
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${local.repo}:environment:aws"]
    }
  }
}

data "aws_iam_policy_document" "trust_bedrock" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:${local.repo}:environment:aws"]
    }
  }
}

resource "aws_iam_role" "plan" {
  name                 = "${var.name_prefix}-gh-plan"
  assume_role_policy   = data.aws_iam_policy_document.trust_plan.json
  max_session_duration = 3600
}

resource "aws_iam_role" "deploy" {
  name                 = "${var.name_prefix}-gh-deploy"
  assume_role_policy   = data.aws_iam_policy_document.trust_deploy.json
  max_session_duration = 3600
}

resource "aws_iam_role" "bedrock" {
  name                 = "${var.name_prefix}-gh-bedrock"
  assume_role_policy   = data.aws_iam_policy_document.trust_bedrock.json
  max_session_duration = 3600
}

# plan: read-only on AWS, plus the state bucket (the lock file needs a write).
resource "aws_iam_role_policy_attachment" "plan_read" {
  role       = aws_iam_role.plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "state_access" {
  statement {
    actions   = ["s3:ListBucket", "s3:GetBucketVersioning"]
    resources = [aws_s3_bucket.state.arn]
  }

  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.state.arn}/*"]
  }
}

resource "aws_iam_role_policy" "plan_state" {
  name   = "state"
  role   = aws_iam_role.plan.id
  policy = data.aws_iam_policy_document.state_access.json
}

resource "aws_iam_role_policy" "deploy_state" {
  name   = "state"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.state_access.json
}

# deploy: the services of the main stack, on resources named with the prefix only.
data "aws_iam_policy_document" "deploy" {
  statement {
    sid       = "Lambda"
    actions   = ["lambda:*"]
    resources = ["arn:aws:lambda:*:${local.account}:function:${var.name_prefix}-*"]
  }

  statement {
    sid       = "Scheduler"
    actions   = ["scheduler:*"]
    resources = ["arn:aws:scheduler:*:${local.account}:schedule*/${var.name_prefix}-*"]
  }

  statement {
    sid       = "ApiGateway"
    actions   = ["apigateway:*"]
    resources = ["arn:aws:apigateway:*::/apis", "arn:aws:apigateway:*::/apis/*", "arn:aws:apigateway:*::/tags/*"]
  }

  statement {
    sid       = "Dynamo"
    actions   = ["dynamodb:*"]
    resources = ["arn:aws:dynamodb:*:${local.account}:table/${var.name_prefix}-*"]
  }

  statement {
    sid     = "SiteBuckets"
    actions = ["s3:*"]
    resources = [
      "arn:aws:s3:::${var.name_prefix}-site-${local.account}",
      "arn:aws:s3:::${var.name_prefix}-site-${local.account}/*",
      "arn:aws:s3:::${var.name_prefix}-shadow-${local.account}",
      "arn:aws:s3:::${var.name_prefix}-shadow-${local.account}/*",
      "arn:aws:s3:::${var.name_prefix}-models-${local.account}",
      "arn:aws:s3:::${var.name_prefix}-models-${local.account}/*",
      "arn:aws:s3:::${var.name_prefix}-lake-${local.account}",
      "arn:aws:s3:::${var.name_prefix}-lake-${local.account}/*",
    ]
  }

  # The monthly retrain task (T491): its own cluster, task definitions and a security group in the default VPC.
  statement {
    sid     = "RetrainEcs"
    actions = ["ecs:*"]
    resources = [
      "arn:aws:ecs:*:${local.account}:cluster/${var.name_prefix}-retrain",
      "arn:aws:ecs:*:${local.account}:task-definition/${var.name_prefix}-retrain:*",
      "arn:aws:ecs:*:${local.account}:task/${var.name_prefix}-retrain/*",
    ]
  }

  statement {
    sid       = "RetrainEcsFamilies"
    actions   = ["ecs:RegisterTaskDefinition", "ecs:DeregisterTaskDefinition", "ecs:DescribeTaskDefinition", "ecs:ListTaskDefinitions", "ecs:TagResource"]
    resources = ["*"]
  }

  statement {
    sid = "RetrainNetwork"
    actions = [
      "ec2:DescribeVpcs", "ec2:DescribeSubnets", "ec2:DescribeSecurityGroups", "ec2:DescribeSecurityGroupRules",
      "ec2:DescribeNetworkInterfaces", "ec2:CreateSecurityGroup", "ec2:DeleteSecurityGroup",
      "ec2:AuthorizeSecurityGroupEgress", "ec2:RevokeSecurityGroupEgress", "ec2:CreateTags",
    ]
    resources = ["*"]
  }

  # The data lake (T492): the Glue catalog and the Athena workgroup, by name prefix.
  statement {
    sid     = "LakeGlue"
    actions = ["glue:*"]
    resources = [
      "arn:aws:glue:*:${local.account}:catalog",
      "arn:aws:glue:*:${local.account}:database/${replace(var.name_prefix, "-", "_")}_*",
      "arn:aws:glue:*:${local.account}:table/${replace(var.name_prefix, "-", "_")}_*/*",
    ]
  }

  statement {
    sid       = "LakeAthena"
    actions   = ["athena:*"]
    resources = ["arn:aws:athena:*:${local.account}:workgroup/${var.name_prefix}-*"]
  }

  # The shadow day state machine (T494).
  statement {
    sid       = "PipelineStates"
    actions   = ["states:*"]
    resources = ["arn:aws:states:*:${local.account}:stateMachine:${var.name_prefix}-*"]
  }

  statement {
    sid       = "Edge"
    actions   = ["cloudfront:*"]
    resources = ["*"]
  }

  statement {
    sid       = "Registry"
    actions   = ["ecr:*"]
    resources = ["arn:aws:ecr:*:${local.account}:repository/${var.name_prefix}-*"]
  }

  statement {
    sid       = "ECRAuth"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }

  # The provider reads a log group with DescribeLogGroups, which accepts no resource name (found on
  # the first llm-lambda apply, 2026-12-05); listing is read-only.
  statement {
    sid       = "LogsList"
    actions   = ["logs:DescribeLogGroups"]
    resources = ["*"]
  }

  statement {
    sid       = "Logs"
    actions   = ["logs:*"]
    resources = ["arn:aws:logs:*:${local.account}:log-group:/aws/*/${var.name_prefix}-*", "arn:aws:logs:*:${local.account}:log-group:/aws/*/${var.name_prefix}-*:*"]
  }

  statement {
    sid       = "Monitoring"
    actions   = ["cloudwatch:*"]
    resources = ["arn:aws:cloudwatch:*:${local.account}:alarm:${var.name_prefix}-*", "arn:aws:cloudwatch::${local.account}:dashboard/${var.name_prefix}-*"]
  }

  statement {
    sid       = "Guardrails"
    actions   = ["bedrock:*Guardrail*"]
    resources = ["*"]
  }

  statement {
    sid       = "RolesOfTheStack"
    actions   = ["iam:CreateRole", "iam:DeleteRole", "iam:GetRole", "iam:PassRole", "iam:TagRole", "iam:UntagRole", "iam:UpdateAssumeRolePolicy", "iam:PutRolePolicy", "iam:GetRolePolicy", "iam:DeleteRolePolicy", "iam:AttachRolePolicy", "iam:DetachRolePolicy", "iam:ListRolePolicies", "iam:ListAttachedRolePolicies", "iam:ListInstanceProfilesForRole"]
    resources = ["arn:aws:iam::${local.account}:role/${var.name_prefix}-app-*"]
  }

  statement {
    sid       = "ReadCost"
    actions   = ["budgets:ViewBudget", "ce:GetCostAndUsage"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "deploy" {
  name   = "stack"
  role   = aws_iam_role.deploy.id
  policy = data.aws_iam_policy_document.deploy.json
}

# bedrock: invoke Ergo (and only Ergo) and run batch jobs through the batch service role.
data "aws_iam_policy_document" "bedrock_service_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["bedrock.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [local.account]
    }
  }
}

resource "aws_iam_role" "batch" {
  name               = "${var.name_prefix}-bedrock-batch"
  assume_role_policy = data.aws_iam_policy_document.bedrock_service_trust.json
}

data "aws_iam_policy_document" "batch_s3" {
  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
    resources = [aws_s3_bucket.batch.arn, "${aws_s3_bucket.batch.arn}/*"]
  }
}

resource "aws_iam_role_policy" "batch" {
  name   = "s3"
  role   = aws_iam_role.batch.id
  policy = data.aws_iam_policy_document.batch_s3.json
}

data "aws_iam_policy_document" "bedrock" {
  statement {
    sid = "InvokeListedModelsOnly"
    actions = [
      "bedrock:InvokeModel",
      "bedrock:InvokeModelWithResponseStream",
    ]
    resources = concat(local.ergo_profile_arns, local.ergo_model_arns, local.haiku_profile_arns, local.haiku_model_arns)
  }

  statement {
    sid       = "BatchJobs"
    actions   = ["bedrock:CreateModelInvocationJob", "bedrock:GetModelInvocationJob", "bedrock:ListModelInvocationJobs", "bedrock:StopModelInvocationJob"]
    resources = ["*"]
  }

  statement {
    sid       = "PassBatchRole"
    actions   = ["iam:PassRole"]
    resources = [aws_iam_role.batch.arn]
  }

  statement {
    sid       = "BatchFiles"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
    resources = [aws_s3_bucket.batch.arn, "${aws_s3_bucket.batch.arn}/*"]
  }
}

resource "aws_iam_role_policy" "bedrock" {
  name   = "ergo"
  role   = aws_iam_role.bedrock.id
  policy = data.aws_iam_policy_document.bedrock.json
}

# ---- hard cost cap -----------------------------------------------------------------------------
# At 100 percent of the monthly budget a budget action attaches this deny-all policy to the deploy
# and Bedrock roles: after that no workflow can create anything or call a model until the owner
# detaches it (docs/project/HUMAN_TODO.md H65).

data "aws_iam_policy_document" "deny_all" {
  statement {
    effect    = "Deny"
    actions   = ["*"]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "deny_all" {
  name   = "${var.name_prefix}-deny-all"
  policy = data.aws_iam_policy_document.deny_all.json
}

data "aws_iam_policy_document" "budgets_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["budgets.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "budget_action" {
  name               = "${var.name_prefix}-budget-action"
  assume_role_policy = data.aws_iam_policy_document.budgets_trust.json
}

data "aws_iam_policy_document" "budget_action" {
  statement {
    actions   = ["iam:AttachRolePolicy", "iam:DetachRolePolicy"]
    resources = concat(
      [aws_iam_role.deploy.arn, aws_iam_role.bedrock.arn],
      [for r in var.budget_extra_denied_roles : "arn:aws:iam::${local.account}:role/${r}"],
    )

    condition {
      test     = "ArnEquals"
      variable = "iam:PolicyARN"
      values   = [aws_iam_policy.deny_all.arn]
    }
  }
}

resource "aws_iam_role_policy" "budget_action" {
  name   = "attach-deny-all"
  role   = aws_iam_role.budget_action.id
  policy = data.aws_iam_policy_document.budget_action.json
}

resource "aws_budgets_budget" "hard_cap" {
  name         = "${var.name_prefix}-hard-cap"
  budget_type  = "COST"
  limit_amount = tostring(var.budget_limit_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  dynamic "notification" {
    for_each = [50, 80, 100]

    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = [var.budget_email]
    }
  }
}

resource "aws_budgets_budget_action" "deny_all" {
  budget_name        = aws_budgets_budget.hard_cap.name
  action_type        = "APPLY_IAM_POLICY"
  approval_model     = "AUTOMATIC"
  notification_type  = "ACTUAL"
  execution_role_arn = aws_iam_role.budget_action.arn

  action_threshold {
    action_threshold_type  = "PERCENTAGE"
    action_threshold_value = 100
  }

  definition {
    iam_action_definition {
      policy_arn = aws_iam_policy.deny_all.arn
      roles      = concat([aws_iam_role.deploy.name, aws_iam_role.bedrock.name], var.budget_extra_denied_roles)
    }
  }

  subscriber {
    subscription_type = "EMAIL"
    address           = var.budget_email
  }

  depends_on = [aws_iam_role_policy.budget_action]
}
