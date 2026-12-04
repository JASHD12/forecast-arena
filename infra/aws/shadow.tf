# The shadow morning job (T470): EventBridge Scheduler starts a Lambda container image that runs the
# core, non-LLM forecasters for the day and writes the result to the shadow bucket. It never writes to
# the ledger and has no GitHub access. `arena ops shadow-parity` compares its output with the sealed
# ledger batch. Nothing here is created unless `enable_shadow` is true.

locals {
  shadow = var.enable_shadow ? 1 : 0
}

resource "aws_s3_bucket" "shadow" {
  count  = local.shadow
  bucket = "${var.name_prefix}-shadow-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_public_access_block" "shadow" {
  count                   = local.shadow
  bucket                  = aws_s3_bucket.shadow[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "shadow" {
  count  = local.shadow
  bucket = aws_s3_bucket.shadow[0].id

  rule {
    id     = "expire"
    status = "Enabled"

    filter {}

    expiration {
      days = 30
    }
  }
}

resource "aws_ecr_repository" "shadow" {
  name                 = "${var.name_prefix}-shadow"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "shadow" {
  repository = aws_ecr_repository.shadow.name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 3 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 3 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_iam_role" "shadow" {
  count              = local.shadow
  name               = "${var.name_prefix}-app-shadow"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "shadow" {
  count = local.shadow

  statement {
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.shadow[0].arn}/shadow/*"]
  }
}

resource "aws_iam_role_policy" "shadow" {
  count  = local.shadow
  name   = "shadow-output"
  role   = aws_iam_role.shadow[0].id
  policy = data.aws_iam_policy_document.shadow[0].json
}

resource "aws_iam_role_policy_attachment" "shadow_logs" {
  count      = local.shadow
  role       = aws_iam_role.shadow[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_cloudwatch_log_group" "shadow" {
  count             = local.shadow
  name              = "/aws/lambda/${var.name_prefix}-shadow"
  retention_in_days = 7
}

resource "aws_lambda_function" "shadow" {
  count         = local.shadow
  function_name = "${var.name_prefix}-shadow"
  role          = aws_iam_role.shadow[0].arn
  package_type  = "Image"
  image_uri     = var.shadow_image
  timeout       = 900
  memory_size   = 3008

  environment {
    variables = {
      SHADOW_BUCKET = aws_s3_bucket.shadow[0].bucket
    }
  }

  depends_on = [aws_cloudwatch_log_group.shadow]
}

data "aws_iam_policy_document" "scheduler_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  count              = local.shadow
  name               = "${var.name_prefix}-app-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume.json
}

resource "aws_iam_role_policy" "scheduler" {
  count = local.shadow
  name  = "invoke-shadow"
  role  = aws_iam_role.scheduler[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat(
      [{
        Effect   = "Allow"
        Action   = "lambda:InvokeFunction"
        Resource = aws_lambda_function.shadow[0].arn
      }],
      local.pipeline == 1 ? [{
        Effect   = "Allow"
        Action   = "states:StartExecution"
        Resource = aws_sfn_state_machine.pipeline[0].arn
      }] : []
    )
  })
}

resource "aws_scheduler_schedule" "shadow" {
  count               = local.shadow
  name                = "${var.name_prefix}-shadow-morning"
  schedule_expression = "cron(5 9 * * ? *)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = local.pipeline == 1 ? aws_sfn_state_machine.pipeline[0].arn : aws_lambda_function.shadow[0].arn
    role_arn = aws_iam_role.scheduler[0].arn
    input    = jsonencode({ job = "morning-shadow" })
  }
}

output "shadow_ecr_url" {
  description = "Where the apply workflow pushes the shadow image."
  value       = aws_ecr_repository.shadow.repository_url
}
