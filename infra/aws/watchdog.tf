# Site-freshness watchdog (T490): EventBridge Scheduler runs a small Lambda every hour. It reads
# api/v1/latest.json from the site bucket and writes the age of its `generated_at` as the metric
# SiteAgeHours; an alarm fires when the published site is more than 30 hours old. It watches the
# daily pipeline from outside GitHub Actions. Read-only on one object. Nothing here is created
# unless `enable_watchdog` is true (it needs the S3 mirror of the site to be filled, H70).
# No notification topic: the alarm shows in the console and on the dashboard; an SNS topic would need
# a new right in the bootstrap stack.

locals {
  watchdog = var.enable_watchdog ? 1 : 0
}

data "aws_iam_policy_document" "lambda_assume_watchdog" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "watchdog" {
  count              = local.watchdog
  name               = "${var.name_prefix}-app-watchdog"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_watchdog.json
}

resource "aws_iam_role_policy" "watchdog" {
  count = local.watchdog
  name  = "read-latest-json"
  role  = aws_iam_role.watchdog[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "s3:GetObject"
      Resource = "${aws_s3_bucket.site.arn}/api/v1/latest.json"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "watchdog_logs" {
  count      = local.watchdog
  role       = aws_iam_role.watchdog[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_cloudwatch_log_group" "watchdog" {
  count             = local.watchdog
  name              = "/aws/lambda/${var.name_prefix}-watchdog"
  retention_in_days = 7
}

resource "aws_lambda_function" "watchdog" {
  count                          = local.watchdog
  function_name                  = "${var.name_prefix}-watchdog"
  role                           = aws_iam_role.watchdog[0].arn
  runtime                        = "python3.12"
  architectures                  = ["arm64"]
  handler                        = "handler.lambda_handler"
  filename                       = var.watchdog_package
  source_code_hash               = var.watchdog_hash
  timeout                        = 10
  memory_size                    = 128
  reserved_concurrent_executions = var.lambda_reserved_concurrency

  environment {
    variables = {
      SITE_BUCKET = aws_s3_bucket.site.bucket
    }
  }

  depends_on = [aws_cloudwatch_log_group.watchdog]
}

resource "aws_iam_role" "watchdog_scheduler" {
  count              = local.watchdog
  name               = "${var.name_prefix}-app-watchdog-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume_watchdog.json
}

data "aws_iam_policy_document" "scheduler_assume_watchdog" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role_policy" "watchdog_scheduler" {
  count = local.watchdog
  name  = "invoke-watchdog"
  role  = aws_iam_role.watchdog_scheduler[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.watchdog[0].arn
    }]
  })
}

resource "aws_scheduler_schedule" "watchdog" {
  count               = local.watchdog
  name                = "${var.name_prefix}-watchdog-hourly"
  schedule_expression = "rate(1 hour)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.watchdog[0].arn
    role_arn = aws_iam_role.watchdog_scheduler[0].arn
    input    = jsonencode({ job = "freshness" })
  }
}

resource "aws_cloudwatch_metric_alarm" "site_stale" {
  count               = local.watchdog
  alarm_name          = "${var.name_prefix}-site-stale"
  alarm_description   = "The published site's latest.json is more than 30 hours old."
  namespace           = "ForecastArena"
  metric_name         = "SiteAgeHours"
  statistic           = "Maximum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = 30
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "breaching"
}
