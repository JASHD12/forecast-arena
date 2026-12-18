output "state_bucket" {
  description = "Terraform state bucket: pass it to `terraform init -backend-config=bucket=...` in infra/aws."
  value       = aws_s3_bucket.state.bucket
}

output "batch_bucket" {
  description = "Bucket for Bedrock batch inference input and output."
  value       = aws_s3_bucket.batch.bucket
}

output "batch_role_arn" {
  description = "Service role Bedrock assumes to read and write the batch bucket (repository variable AWS_BATCH_ROLE)."
  value       = aws_iam_role.batch.arn
}

output "role_plan_arn" {
  description = "Repository variable AWS_ROLE_PLAN."
  value       = aws_iam_role.plan.arn
}

output "role_deploy_arn" {
  description = "Repository variable AWS_ROLE_DEPLOY."
  value       = aws_iam_role.deploy.arn
}

output "role_bedrock_arn" {
  description = "Repository variable AWS_ROLE_BEDROCK."
  value       = aws_iam_role.bedrock.arn
}
