terraform {
  required_version = ">= 1.11" # write-only arguments keep secrets out of state
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.7" }
  }
  # Local state on purpose: one person, a stack that lives for a few hours. A team would use S3 with locking.
}

provider "aws" {
  region              = var.region
  allowed_account_ids = var.account_id == "" ? null : [var.account_id]
  default_tags { tags = local.tags }
}
