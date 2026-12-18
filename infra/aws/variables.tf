variable "region" {
  description = "AWS region. eu-north-1 (Stockholm) is the only region where the account's service control policy allows creating buckets, Lambdas and tables (checked 2026-12-04)."
  type        = string
  default     = "eu-north-1"
}

variable "name_prefix" {
  description = "Prefix of every resource name."
  type        = string
  default     = "forecast-arena"
}

variable "enable_container_api" {
  description = "Create the ECS Fargate service and load balancer (about US$16/month for the load balancer alone). Off by default: the US$10 cap."
  type        = bool
  default     = false
}

variable "api_image" {
  description = "Container image of the REST API, for example <account>.dkr.ecr.<region>.amazonaws.com/forecast-arena-api:<tag>. Only used when enable_container_api is true."
  type        = string
  default     = ""
}

variable "api_desired_count" {
  description = "Number of API tasks (0 switches the service off without destroying it)."
  type        = number
  default     = 1
}

variable "enable_ask_api" {
  description = "Create the opt-in Ask API (Lambda + HTTP API + counter table + Bedrock Guardrail). Needs the owner's SPEC decision H68; off by default."
  type        = bool
  default     = false
}

variable "ask_api_package" {
  description = "Zip of apps/ask_api built by the apply workflow (scripts/build_ask_api.sh)."
  type        = string
  default     = "../../build/ask_api.zip"
}

variable "ask_api_hash" {
  description = "Base64 SHA-256 of the zip (the apply workflow passes `openssl dgst -sha256 -binary | base64`); kept as a variable so `terraform validate` needs no file."
  type        = string
  default     = ""
}

variable "bedrock_region" {
  description = "Region the Ask API sends model calls to. Empty means the stack region. Model calls are allowed from any region by the account policy, but the guardrail lives in the stack region, so leave this empty unless Ergo is not available there."
  type        = string
  default     = ""
}

variable "ask_model_id" {
  description = "EU geographic inference profile the Ask API calls (eu.*). `global.` and `us.` profiles may process prompts outside the EU, so they are refused (DECISIONS 2026-12-04). Verify the id, its Regions and price in the Bedrock console before setting it."
  type        = string
  default     = ""

  validation {
    condition     = var.ask_model_id == "" || startswith(var.ask_model_id, "eu.")
    error_message = "ask_model_id must be an EU inference profile (eu.*) or empty."
  }
}

variable "ask_price_in_usd_per_m" {
  description = "Input price of the Ask API model in US$ per 1M tokens (from the Bedrock pricing page); the cost meter needs it."
  type        = number
  default     = 0
}

variable "ask_price_out_usd_per_m" {
  description = "Output price of the Ask API model in US$ per 1M tokens."
  type        = number
  default     = 0
}

variable "ask_daily_call_limit" {
  description = "Hard limit of model calls per UTC day (the counter table refuses above it). 20 since 2026-12-04: the owner wants the Ask API cost minimal."
  type        = number
  default     = 20
}

variable "ask_monthly_usd_limit" {
  description = "Hard limit of the Ask API's own spend meter per month, in US dollars. 1 since 2026-12-04 (owner: keep the cost minimal)."
  type        = number
  default     = 1
}

variable "ask_allowed_origins" {
  description = "Origins allowed by CORS (the Pages site and the CloudFront mirror)."
  type        = list(string)
  default     = ["https://jashd12.github.io"]
}

variable "enable_shadow" {
  description = "Create the shadow morning job (EventBridge Scheduler + Lambda container image + shadow bucket)."
  type        = bool
  default     = false
}

variable "shadow_image" {
  description = "Image URI of the shadow job in the shadow ECR repository (built by the apply workflow)."
  type        = string
  default     = ""
}

variable "enable_watchdog" {
  description = "Create the hourly site-freshness watchdog Lambda and its alarm (needs the S3 mirror to be filled)."
  type        = bool
  default     = false
}

variable "watchdog_package" {
  description = "Path of the watchdog Lambda zip (built by scripts/build_watchdog.sh)."
  type        = string
  default     = "../../build/watchdog.zip"
}

variable "watchdog_hash" {
  description = "Base64 SHA-256 of the watchdog zip (a variable so `terraform validate` needs no file)."
  type        = string
  default     = ""
}

variable "enable_retrain" {
  description = "Create the monthly retrain task on Fargate Spot (needs retrain_image)."
  type        = bool
  default     = false
}

variable "retrain_image" {
  description = "Retrain image URI (printed by the retrain-image workflow)."
  type        = string
  default     = ""
}

variable "enable_lake" {
  description = "Create the Parquet data lake bucket, the Glue catalog and the Athena workgroup (bytes-scanned limit 10 MiB per query)."
  type        = bool
  default     = false
}

variable "enable_pipeline" {
  description = "Start the shadow day through a Step Functions state machine (retries, failure state, alarm). Needs enable_shadow."
  type        = bool
  default     = false
}

variable "enable_llm_lambda" {
  description = "Create the serverless llama.cpp Lambda (arm64 container, invoked only by llm-lambda-bench.yml; needs llm_lambda_image)."
  type        = bool
  default     = false
}

variable "llm_lambda_image" {
  description = "Image URI of the serverless llama.cpp function (printed by the llm-lambda-bench workflow)."
  type        = string
  default     = ""
}

variable "llm_lambda_memory_mb" {
  description = "Memory of the serverless llama.cpp function in MB (this account is capped at 3,008 until a Service Quotas increase; about 1.8 GB per vCPU)."
  type        = number
  default     = 3008
}

variable "lambda_reserved_concurrency" {
  description = "Reserved concurrency of the watchdog and the serverless model (-1 = none). This account's quota is 10, so Lambda refuses any reservation; use 1 only after a Service Quotas raise."
  type        = number
  default     = -1
}
