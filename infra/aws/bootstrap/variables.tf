variable "region" {
  description = "Region of the state bucket and the batch bucket. eu-north-1 (Stockholm) is the only region where the account's service control policy allows creating buckets (checked 2026-12-04); Bedrock model calls are allowed from any region."
  type        = string
  default     = "eu-north-1"
}

variable "name_prefix" {
  description = "Prefix of every resource name."
  type        = string
  default     = "forecast-arena"
}

variable "github_subject_prefix" {
  description = "Prefix of the GitHub OIDC subject claim. This repository uses immutable claims (owner@id/name@id), shown in Settings, Actions, General, OIDC."
  type        = string
  default     = "JASHD12@77898132/forecast-arena@1455059307"
}

variable "budget_limit_usd" {
  description = "Hard monthly cap. At 100 percent a budget action attaches a deny-all policy to the deploy and Bedrock roles."
  type        = number
  default     = 10
}

variable "budget_email" {
  description = "Address that receives the budget alerts at 50, 80 and 100 percent."
  type        = string
}

variable "budget_extra_denied_roles" {
  description = "Names of the Lambda roles of the main stack (for example forecast-arena-app-ask, forecast-arena-app-shadow) that the 100 percent budget action also locks. Only roles that exist can be listed; leave empty until the main stack has created them."
  type        = list(string)
  default     = []

  validation {
    condition     = alltrue([for r in var.budget_extra_denied_roles : startswith(r, "${var.name_prefix}-app-")])
    error_message = "Only roles named <name_prefix>-app-* may be listed."
  }
}
