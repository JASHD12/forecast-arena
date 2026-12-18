# Serverless llama.cpp (T495, lab/prereg/serverless-llm-r1.md): the pinned open model in an arm64
# Lambda container image, invoked only by the manual workflow llm-lambda-bench.yml on the public
# golden questions. No Function URL, no API Gateway, no schedule, no visitor input: cost is bounded
# by that, a 300 s timeout, sequential calls and the account budget (a reservation needs a quota raise). Nothing here is created unless
# `enable_llm_lambda` is true; it needs the image built by the same workflow (llm_lambda_image).

locals {
  llm_lambda = var.enable_llm_lambda ? 1 : 0
}

resource "aws_ecr_repository" "llm" {
  name                 = "${var.name_prefix}-llm"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "llm" {
  repository = aws_ecr_repository.llm.name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 2 images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 2
      }
      action = { type = "expire" }
    }]
  })
}

data "aws_iam_policy_document" "lambda_assume_llm" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "llm" {
  count              = local.llm_lambda
  name               = "${var.name_prefix}-app-llm"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_llm.json
}

resource "aws_iam_role_policy_attachment" "llm_logs" {
  count      = local.llm_lambda
  role       = aws_iam_role.llm[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_cloudwatch_log_group" "llm" {
  count             = local.llm_lambda
  name              = "/aws/lambda/${var.name_prefix}-llm"
  retention_in_days = 7
}

resource "aws_lambda_function" "llm" {
  count                          = local.llm_lambda
  function_name                  = "${var.name_prefix}-llm"
  role                           = aws_iam_role.llm[0].arn
  package_type                   = "Image"
  image_uri                      = var.llm_lambda_image
  architectures                  = ["arm64"]
  timeout                        = 300
  memory_size                    = var.llm_lambda_memory_mb
  reserved_concurrent_executions = var.lambda_reserved_concurrency

  depends_on = [aws_cloudwatch_log_group.llm]
}
