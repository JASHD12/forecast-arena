variable "region" {
  description = "Region of the state bucket and the roles' Bedrock access (Ergo's US profile routes through us-east-2)."
  type        = string
  default     = "us-east-2"
}

variable "name_prefix" {
  description = "Prefix of every resource name."
  type        = string
  default     = "forecast-arena"
}

variable "github_repository" {
  description = "owner/name of the repository whose workflows may assume the roles."
  type        = string
  default     = "JASHD12/forecast-arena"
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
