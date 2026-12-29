# Larkspur on AWS: ephemeral. Bring up with ./up.sh, take down with ./down.sh the same day.
#
#   user --HTTPS--> CloudFront --VPC origin--> internal ALB --> Fargate (app) --> RDS Postgres (pgvector)
#                                                                    |--> OpenAI, Cognito keys (HTTPS out)
#
# No NAT gateway: tasks sit in public subnets with a public IP for outbound calls, and accept traffic only
# from the ALB. The ALB and the database have no public address.

locals {
  name   = "larkspur-poc"
  tags   = { Project = "larkspur-poc", Ephemeral = "true", ManagedBy = "terraform" }
  openai = var.model != "mock"
  azs    = slice(data.aws_availability_zones.up.names, 0, 2)
  users  = { for u in jsondecode(file("${path.module}/../../corpus/data/users.json")) : u.sub => u }
}

data "aws_availability_zones" "up" {
  state = "available"
  filter {
    name   = "opt-in-status"
    values = ["opt-in-not-required"]
  }
}
