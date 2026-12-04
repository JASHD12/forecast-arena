# Monthly retrain of the power `ml` challenger on ECS Fargate Spot (T491, lab/prereg/aws-retrain-r1.md).
# EventBridge Scheduler starts one arm64 task a month; it trains, scores the model on a held-out window
# and writes models/ml_power/<date>/ to its own bucket. It promotes nothing and never touches the
# ledger. No load balancer, no NAT gateway, no always-on service: the task exists only while it runs.
# Nothing here is created unless `enable_retrain` is true (it needs the image of retrain-image.yml).

locals {
  retrain = var.enable_retrain ? 1 : 0
}

data "aws_vpc" "retrain" {
  count   = local.retrain
  default = true
}

data "aws_subnets" "retrain" {
  count = local.retrain

  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.retrain[0].id]
  }
}

resource "aws_s3_bucket" "models" {
  count  = local.retrain
  bucket = "${var.name_prefix}-models-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_public_access_block" "models" {
  count                   = local.retrain
  bucket                  = aws_s3_bucket.models[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "models" {
  count  = local.retrain
  bucket = aws_s3_bucket.models[0].id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_ecr_repository" "retrain" {
  name                 = "${var.name_prefix}-retrain"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "retrain" {
  repository = aws_ecr_repository.retrain.name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 3 images"
      selection = {
        tagStatus   = "any"
        countType   = "imageCountMoreThan"
        countNumber = 3
      }
      action = { type = "expire" }
    }]
  })
}

resource "aws_cloudwatch_log_group" "retrain" {
  count             = local.retrain
  name              = "/aws/ecs/${var.name_prefix}-retrain"
  retention_in_days = 14
}

resource "aws_ecs_cluster" "retrain" {
  count = local.retrain
  name  = "${var.name_prefix}-retrain"
}

resource "aws_ecs_cluster_capacity_providers" "retrain" {
  count              = local.retrain
  cluster_name       = aws_ecs_cluster.retrain[0].name
  capacity_providers = ["FARGATE_SPOT"]
}

resource "aws_iam_role" "retrain_execution" {
  count              = local.retrain
  name               = "${var.name_prefix}-app-retrain-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy_attachment" "retrain_execution" {
  count      = local.retrain
  role       = aws_iam_role.retrain_execution[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role" "retrain_task" {
  count              = local.retrain
  name               = "${var.name_prefix}-app-retrain-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy" "retrain_task" {
  count = local.retrain
  name  = "write-models"
  role  = aws_iam_role.retrain_task[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "s3:PutObject"
      Resource = "${aws_s3_bucket.models[0].arn}/models/*"
    }]
  })
}

resource "aws_security_group" "retrain" {
  count       = local.retrain
  name_prefix = "${var.name_prefix}-retrain-"
  description = "Retrain task: outbound HTTPS only, nothing inbound"
  vpc_id      = data.aws_vpc.retrain[0].id

  egress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_ecs_task_definition" "retrain" {
  count                    = local.retrain
  family                   = "${var.name_prefix}-retrain"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 1024
  memory                   = 4096
  execution_role_arn       = aws_iam_role.retrain_execution[0].arn
  task_role_arn            = aws_iam_role.retrain_task[0].arn

  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }

  container_definitions = jsonencode([
    {
      name      = "retrain"
      image     = var.retrain_image
      essential = true
      environment = [
        { name = "MODELS_BUCKET", value = aws_s3_bucket.models[0].bucket }
      ]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.retrain[0].name
          awslogs-region        = var.region
          awslogs-stream-prefix = "retrain"
        }
      }
    }
  ])

  lifecycle {
    precondition {
      condition     = var.retrain_image != ""
      error_message = "Set retrain_image (printed by the retrain-image workflow) before enabling the retrain task."
    }
  }
}

data "aws_iam_policy_document" "retrain_scheduler_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "retrain_scheduler" {
  count              = local.retrain
  name               = "${var.name_prefix}-app-retrain-scheduler"
  assume_role_policy = data.aws_iam_policy_document.retrain_scheduler_assume.json
}

resource "aws_iam_role_policy" "retrain_scheduler" {
  count = local.retrain
  name  = "run-retrain-task"
  role  = aws_iam_role.retrain_scheduler[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "ecs:RunTask"
        Resource = aws_ecs_task_definition.retrain[0].arn_without_revision
      },
      {
        Effect   = "Allow"
        Action   = "iam:PassRole"
        Resource = [aws_iam_role.retrain_execution[0].arn, aws_iam_role.retrain_task[0].arn]
      }
    ]
  })
}

resource "aws_scheduler_schedule" "retrain" {
  count               = local.retrain
  name                = "${var.name_prefix}-retrain-monthly"
  schedule_expression = "cron(0 3 1 * ? *)"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_ecs_cluster.retrain[0].arn
    role_arn = aws_iam_role.retrain_scheduler[0].arn

    ecs_parameters {
      task_definition_arn = aws_ecs_task_definition.retrain[0].arn
      task_count          = 1

      capacity_provider_strategy {
        capacity_provider = "FARGATE_SPOT"
        weight            = 1
      }

      network_configuration {
        assign_public_ip = true
        subnets          = data.aws_subnets.retrain[0].ids
        security_groups  = [aws_security_group.retrain[0].id]
      }
    }
  }
}

output "retrain_ecr_url" {
  description = "Where retrain-image.yml pushes the retrain image."
  value       = aws_ecr_repository.retrain.repository_url
}
