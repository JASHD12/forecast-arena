# CloudWatch dashboard and alarms (T473). The Lambdas write embedded-metric-format lines (namespace
# ForecastArena); the alarms need no extra service. Created with the Ask API.

resource "aws_cloudwatch_metric_alarm" "ask_errors" {
  count               = local.ask
  alarm_name          = "${var.name_prefix}-ask-errors"
  alarm_description   = "The Ask API Lambda returned errors."
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = aws_lambda_function.ask[0].function_name }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 3
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_metric_alarm" "ask_spend" {
  count               = local.ask
  alarm_name          = "${var.name_prefix}-ask-spend"
  alarm_description   = "The Ask API's own dollar meter passed 80 percent of its monthly limit."
  namespace           = "ForecastArena"
  metric_name         = "AskSpendUsdMonth"
  statistic           = "Maximum"
  period              = 3600
  evaluation_periods  = 1
  threshold           = var.ask_monthly_usd_limit * 0.8
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_dashboard" "main" {
  count          = local.ask
  dashboard_name = "${var.name_prefix}-main"

  dashboard_body = jsonencode({
    widgets = [
      {
        type       = "metric"
        x          = 0
        y          = 0
        width      = 12
        height     = 6
        properties = {
          title   = "Ask API calls and refusals"
          region  = var.region
          metrics = [["ForecastArena", "AskCalls"], ["ForecastArena", "AskRefusals"]]
          stat    = "Sum"
          period  = 3600
        }
      },
      {
        type       = "metric"
        x          = 12
        y          = 0
        width      = 12
        height     = 6
        properties = {
          title   = "Ask API spend this month (US$)"
          region  = var.region
          metrics = [["ForecastArena", "AskSpendUsdMonth"]]
          stat    = "Maximum"
          period  = 3600
        }
      }
    ]
  })
}
