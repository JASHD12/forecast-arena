# Forecast Arena on AWS, as code (T292). Nothing here has been applied: the project runs on GitHub
# Actions and GitHub Pages, and no AWS account is attached to it. `terraform fmt -check` and
# `terraform validate` run in CI (job `terraform`); the S3 upload path (`arena export s3`) is
# tested against an S3 emulator in the unit tests.
#
# Static site:  private S3 bucket -> CloudFront (origin access control, HTTPS, no public bucket)
# REST API:     ECR image -> ECS Fargate service -> application load balancer, designed but OFF by default
#               (`enable_container_api = false`): the load balancer alone costs about US$16 a month, over
#               the US$10 cap. The Lambda API in `ask_api.tf` replaces it.
# Operations:   CloudWatch log group, least-privilege task roles, the cost cap lives in the bootstrap
#
# Deliberately left out (a demo is not production): a custom domain and ACM certificate (so the load
# balancer listens on HTTP only), a VPC of its own (the default VPC is used), autoscaling, WAF.

data "aws_caller_identity" "current" {}

# Only read when the container API is on: the deploy role has no EC2 rights, and the default stack
# (S3, CloudFront, Lambda) needs none.
data "aws_vpc" "default" {
  count   = var.enable_container_api ? 1 : 0
  default = true
}

data "aws_subnets" "default" {
  count = var.enable_container_api ? 1 : 0

  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default[0].id]
  }
}

locals {
  site_bucket = "${var.name_prefix}-site-${data.aws_caller_identity.current.account_id}"
}

# ---- static site -------------------------------------------------------------------------------

resource "aws_s3_bucket" "site" {
  bucket = local.site_bucket
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "site" {
  bucket = aws_s3_bucket.site.id

  versioning_configuration {
    status = "Enabled"
  }
}

# Cost: every publish would otherwise keep a full old copy of the site for ever.
resource "aws_s3_bucket_lifecycle_configuration" "site" {
  bucket = aws_s3_bucket.site.id

  rule {
    id     = "expire-old-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 7
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = 1
    }
  }

  depends_on = [aws_s3_bucket_versioning.site]
}

resource "aws_s3_bucket_server_side_encryption_configuration" "site" {
  bucket = aws_s3_bucket.site.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_cloudfront_origin_access_control" "site" {
  name                              = "${var.name_prefix}-site"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_distribution" "site" {
  enabled             = true
  default_root_object = "index.html"
  price_class         = "PriceClass_100"
  comment             = "Forecast Arena static site"
  # Privacy: no `logging_config` on purpose, so CloudFront keeps no access logs with visitor IPs
  # (tests/unit/test_aws_workflows.py). Edge servers still handle the request as a processor.

  origin {
    domain_name              = aws_s3_bucket.site.bucket_regional_domain_name
    origin_id                = "site"
    origin_access_control_id = aws_cloudfront_origin_access_control.site.id
  }

  default_cache_behavior {
    target_origin_id       = "site"
    viewer_protocol_policy = "redirect-to-https"
    allowed_methods        = ["GET", "HEAD"]
    cached_methods         = ["GET", "HEAD"]
    compress               = true
    # AWS managed cache policy "CachingOptimized"
    cache_policy_id = "658327ea-f89d-4fab-a63d-7e88639e58f6"
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}

data "aws_iam_policy_document" "site_bucket" {
  statement {
    sid       = "AllowCloudFrontRead"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.site.arn}/*"]

    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "AWS:SourceArn"
      values   = [aws_cloudfront_distribution.site.arn]
    }
  }
}

resource "aws_s3_bucket_policy" "site" {
  bucket = aws_s3_bucket.site.id
  policy = data.aws_iam_policy_document.site_bucket.json
}

# ---- REST API ----------------------------------------------------------------------------------

resource "aws_ecr_repository" "api" {
  name                 = "${var.name_prefix}-api"
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecr_lifecycle_policy" "api" {
  repository = aws_ecr_repository.api.name

  policy = jsonencode({
    rules = [{
      rulePriority = 1
      description  = "Keep the last 5 images"
      selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 5 }
      action       = { type = "expire" }
    }]
  })
}

resource "aws_cloudwatch_log_group" "api" {
  count = var.enable_container_api ? 1 : 0

  name              = "/ecs/${var.name_prefix}-api"
  retention_in_days = 30
}

data "aws_iam_policy_document" "ecs_tasks_assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# Pulls the image and writes logs. The container itself needs no AWS permission (it serves a
# read-only snapshot), so the task role has none.
resource "aws_iam_role" "task_execution" {
  count = var.enable_container_api ? 1 : 0

  name               = "${var.name_prefix}-app-task-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy_attachment" "task_execution" {
  count = var.enable_container_api ? 1 : 0

  role       = aws_iam_role.task_execution[0].name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role" "task" {
  count = var.enable_container_api ? 1 : 0

  name               = "${var.name_prefix}-app-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_ecs_cluster" "main" {
  count = var.enable_container_api ? 1 : 0

  name = var.name_prefix

  setting {
    name  = "containerInsights"
    value = "enabled"
  }
}

resource "aws_ecs_task_definition" "api" {
  count = var.enable_container_api ? 1 : 0

  family                   = "${var.name_prefix}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.task_execution[0].arn
  task_role_arn            = aws_iam_role.task[0].arn

  container_definitions = jsonencode([
    {
      name         = "api"
      image        = var.api_image
      essential    = true
      portMappings = [{ containerPort = 8000, protocol = "tcp" }]
      command      = [".venv/bin/arena", "--ledger-dir", "/tmp/ledger", "api", "--host", "0.0.0.0", "--port", "8000"]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.api[0].name
          awslogs-region        = var.region
          awslogs-stream-prefix = "api"
        }
      }
    }
  ])
}

resource "aws_security_group" "alb" {
  count = var.enable_container_api ? 1 : 0

  name_prefix = "${var.name_prefix}-alb-"
  description = "Public HTTP to the load balancer"
  vpc_id      = data.aws_vpc.default[0].id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "service" {
  count = var.enable_container_api ? 1 : 0

  name_prefix = "${var.name_prefix}-service-"
  description = "API tasks: port 8000 from the load balancer only"
  vpc_id      = data.aws_vpc.default[0].id

  ingress {
    from_port       = 8000
    to_port         = 8000
    protocol        = "tcp"
    security_groups = [aws_security_group.alb[0].id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_lb" "api" {
  count = var.enable_container_api ? 1 : 0

  name               = "${var.name_prefix}-api"
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb[0].id]
  subnets            = data.aws_subnets.default[0].ids
}

resource "aws_lb_target_group" "api" {
  count = var.enable_container_api ? 1 : 0

  name        = "${var.name_prefix}-api"
  port        = 8000
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = data.aws_vpc.default[0].id

  health_check {
    path    = "/health"
    matcher = "200"
  }
}

resource "aws_lb_listener" "http" {
  count = var.enable_container_api ? 1 : 0

  load_balancer_arn = aws_lb.api[0].arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.api[0].arn
  }
}

resource "aws_ecs_service" "api" {
  count = var.enable_container_api ? 1 : 0

  name            = "${var.name_prefix}-api"
  cluster         = aws_ecs_cluster.main[0].id
  task_definition = aws_ecs_task_definition.api[0].arn
  desired_count   = var.api_desired_count
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = data.aws_subnets.default[0].ids
    security_groups  = [aws_security_group.service[0].id]
    assign_public_ip = true
  }

  load_balancer {
    target_group_arn = aws_lb_target_group.api[0].arn
    container_name   = "api"
    container_port   = 8000
  }

  depends_on = [aws_lb_listener.http]
}

# ---- cost guard --------------------------------------------------------------------------------
# The cost cap is the hard-cap budget of the bootstrap (infra/aws/bootstrap): mail at 50, 80 and 100
# percent and a deny-all action at 100 percent. The deploy role has no budget write rights, so this
# stack creates no budget of its own.
