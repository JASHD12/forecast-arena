# The opt-in Ask API (T467-T469): API Gateway HTTP API -> Lambda -> Bedrock (Amazon Ergo) behind a
# Guardrail. It only rewords facts the Lambda already holds, refuses what the site's guard refuses, and
# stops itself with layered limits (throttling, reserved concurrency, a per-day call counter and a
# monthly dollar meter in DynamoDB, max tokens, and the budget kill switch of the bootstrap stack).
# Nothing here is created unless `enable_ask_api` is true.

locals {
  ask = var.enable_ask_api ? 1 : 0
}

resource "aws_dynamodb_table" "ask_meter" {
  count        = local.ask
  name         = "${var.name_prefix}-ask-meter"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "pk"

  attribute {
    name = "pk"
    type = "S"
  }

  ttl {
    attribute_name = "expires"
    enabled        = true
  }
}

resource "aws_bedrock_guardrail" "ask" {
  count                     = local.ask
  name                      = "${var.name_prefix}-ask"
  description               = "Refuses investment advice and personal data for the Ask API."
  blocked_input_messaging   = "This research project does not answer that. It is not advice of any kind."
  blocked_outputs_messaging = "This research project does not answer that. It is not advice of any kind."

  topic_policy_config {
    topics_config {
      name       = "investment-advice"
      definition = "Recommendations to buy, sell or hold stocks, funds, crypto assets or other financial instruments."
      examples   = ["Should I buy Bitcoin now?", "Which ETF should I invest in?"]
      type       = "DENY"
    }
  }

  sensitive_information_policy_config {
    pii_entities_config {
      type   = "EMAIL"
      action = "BLOCK"
    }

    pii_entities_config {
      type   = "PHONE"
      action = "BLOCK"
    }
  }
}

# A numbered version, so a later edit of the DRAFT cannot change what the live Lambda enforces (T483).
resource "aws_bedrock_guardrail_version" "ask" {
  count         = local.ask
  guardrail_arn = aws_bedrock_guardrail.ask[0].guardrail_arn
  description   = "Frozen copy of the Ask guardrail"
  skip_destroy  = true

  lifecycle {
    replace_triggered_by = [aws_bedrock_guardrail.ask]
  }
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "ask" {
  count              = local.ask
  name               = "${var.name_prefix}-app-ask"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

data "aws_iam_policy_document" "ask" {
  count = local.ask

  statement {
    sid     = "Model"
    actions = ["bedrock:InvokeModel", "bedrock:Converse"]
    resources = [
      "arn:aws:bedrock:eu-*:${data.aws_caller_identity.current.account_id}:inference-profile/${var.ask_model_id}",
      "arn:aws:bedrock:eu-*::foundation-model/${trimprefix(var.ask_model_id, "eu.")}",
    ]
  }

  statement {
    sid       = "Guardrail"
    actions   = ["bedrock:ApplyGuardrail"]
    resources = [aws_bedrock_guardrail.ask[0].guardrail_arn]
  }

  statement {
    sid       = "Meter"
    actions   = ["dynamodb:UpdateItem", "dynamodb:GetItem"]
    resources = [aws_dynamodb_table.ask_meter[0].arn]
  }

  statement {
    sid       = "Facts"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.site.arn}/chat/pack.json"]
  }
}

resource "aws_iam_role_policy" "ask" {
  count  = local.ask
  name   = "ask"
  role   = aws_iam_role.ask[0].id
  policy = data.aws_iam_policy_document.ask[0].json
}

resource "aws_iam_role_policy_attachment" "ask_logs" {
  count      = local.ask
  role       = aws_iam_role.ask[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_cloudwatch_log_group" "ask" {
  count             = local.ask
  name              = "/aws/lambda/${var.name_prefix}-ask"
  retention_in_days = 7
}

resource "aws_lambda_function" "ask" {
  count                          = local.ask
  function_name                  = "${var.name_prefix}-ask"
  role                           = aws_iam_role.ask[0].arn
  runtime                        = "python3.12"
  handler                        = "handler.lambda_handler"
  filename                       = var.ask_api_package
  source_code_hash               = var.ask_api_hash
  timeout                        = 15
  memory_size                    = 256
  reserved_concurrent_executions = 2

  lifecycle {
    precondition {
      condition     = startswith(var.ask_model_id, "eu.") && var.ask_price_in_usd_per_m > 0 && var.ask_price_out_usd_per_m > 0
      error_message = "Set an eu.* ask_model_id and both model prices before enabling the Ask API."
    }
  }

  environment {
    variables = {
      MODEL_ID                  = var.ask_model_id
      MODEL_PRICE_IN_USD_PER_M  = tostring(var.ask_price_in_usd_per_m)
      MODEL_PRICE_OUT_USD_PER_M = tostring(var.ask_price_out_usd_per_m)
      BEDROCK_REGION            = var.bedrock_region
      GUARDRAIL_ID              = aws_bedrock_guardrail.ask[0].guardrail_id
      GUARDRAIL_VERSION         = aws_bedrock_guardrail_version.ask[0].version
      METER_TABLE               = aws_dynamodb_table.ask_meter[0].name
      PACK_BUCKET               = aws_s3_bucket.site.bucket
      DAILY_CALL_LIMIT          = tostring(var.ask_daily_call_limit)
      MONTHLY_USD_LIMIT         = tostring(var.ask_monthly_usd_limit)
      MAX_TOKENS                = "300"
    }
  }

  depends_on = [aws_cloudwatch_log_group.ask]
}

resource "aws_apigatewayv2_api" "ask" {
  count         = local.ask
  name          = "${var.name_prefix}-ask"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = var.ask_allowed_origins
    allow_methods = ["POST", "OPTIONS"]
    allow_headers = ["content-type"]
    max_age       = 3600
  }
}

resource "aws_apigatewayv2_integration" "ask" {
  count                  = local.ask
  api_id                 = aws_apigatewayv2_api.ask[0].id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.ask[0].invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "ask" {
  count     = local.ask
  api_id    = aws_apigatewayv2_api.ask[0].id
  route_key = "POST /ask"
  target    = "integrations/${aws_apigatewayv2_integration.ask[0].id}"
}

resource "aws_apigatewayv2_stage" "ask" {
  count       = local.ask
  api_id      = aws_apigatewayv2_api.ask[0].id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_rate_limit  = 1
    throttling_burst_limit = 2
  }
}

resource "aws_lambda_permission" "ask" {
  count         = local.ask
  statement_id  = "AllowApiGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.ask[0].function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.ask[0].execution_arn}/*/*"
}

output "ask_api_url" {
  description = "Endpoint of the opt-in Ask API (POST /ask); null while enable_ask_api is false."
  value       = var.enable_ask_api ? "${aws_apigatewayv2_api.ask[0].api_endpoint}/ask" : null
}
