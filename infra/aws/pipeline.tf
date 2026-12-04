# The shadow day as a Step Functions state machine (T494): replay, then check that rows with a
# probability came out, with retries and a failure state. The existing daily schedule starts it
# instead of the bare Lambda when `enable_pipeline` is true (it needs `enable_shadow`). An alarm on
# the service's own ExecutionsFailed metric shows a failed day. Nothing here is created otherwise.

locals {
  pipeline = var.enable_pipeline && var.enable_shadow ? 1 : 0
}

data "aws_iam_policy_document" "states_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "pipeline" {
  count              = local.pipeline
  name               = "${var.name_prefix}-app-pipeline"
  assume_role_policy = data.aws_iam_policy_document.states_assume.json
}

resource "aws_iam_role_policy" "pipeline" {
  count = local.pipeline
  name  = "invoke-shadow"
  role  = aws_iam_role.pipeline[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.shadow[0].arn
    }]
  })
}

resource "aws_sfn_state_machine" "pipeline" {
  count    = local.pipeline
  name     = "${var.name_prefix}-shadow-day"
  role_arn = aws_iam_role.pipeline[0].arn
  type     = "STANDARD"

  definition = templatefile("${path.module}/state_machine.asl.json", {
    shadow_lambda_arn = aws_lambda_function.shadow[0].arn
  })
}

resource "aws_cloudwatch_metric_alarm" "pipeline_failed" {
  count               = local.pipeline
  alarm_name          = "${var.name_prefix}-shadow-day-failed"
  alarm_description   = "The shadow day state machine ended in a failure."
  namespace           = "AWS/States"
  metric_name         = "ExecutionsFailed"
  dimensions          = { StateMachineArn = aws_sfn_state_machine.pipeline[0].arn }
  statistic           = "Sum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}
