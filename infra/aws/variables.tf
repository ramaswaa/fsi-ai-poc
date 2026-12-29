variable "region" {
  type    = string
  default = "eu-west-1"
}

variable "account_id" {
  description = "If set, Terraform refuses to touch any other AWS account. up.sh always sets it."
  type        = string
  default     = ""
}

variable "image_tag" {
  description = "Image tag in ECR. up.sh sets it; the image is pushed after the apply, before the service starts."
  type        = string
  default     = "none"
}

variable "model" {
  description = "\"mock\" (no OpenAI key, no spend) or an OpenAI model id, e.g. gpt-6.1-terra."
  type        = string
  default     = "mock"
}

variable "run_cap_eur" {
  description = "Model spend cap for the life of one app task (the app's own breaker)."
  type        = number
  default     = 1
}

variable "as_of" {
  description = "Date used for document validity; fixed so answers match the eval set."
  type        = string
  default     = "2026-12-21"
}

variable "alert_email" {
  description = "If set, creates an account-wide USD 10/month AWS budget with email alerts."
  type        = string
  default     = ""
}
