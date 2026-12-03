# Remote state in the bucket the bootstrap stack creates (bootstrap/). The bucket name is not stored
# here: `terraform init -backend-config="bucket=<state_bucket output>"`. A native lock file in the
# bucket replaces a DynamoDB lock table (Terraform >= 1.10).
terraform {
  backend "s3" {
    key          = "forecast-arena/main.tfstate"
    region       = "eu-north-1"
    encrypt      = true
    use_lockfile = true
  }
}
