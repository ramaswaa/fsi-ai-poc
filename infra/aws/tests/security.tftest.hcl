# Offline: `terraform test` with a mocked AWS provider. No credentials, nothing is created.
# Checks what this configuration asks for, not how AWS behaves.
mock_provider "aws" {
  override_data {
    target = data.aws_availability_zones.up
    values = { names = ["eu-west-1a", "eu-west-1b", "eu-west-1c"] }
  }
  mock_resource "aws_db_instance" {
    defaults = {
      address            = "db.example.internal"
      master_user_secret = [{ secret_arn = "arn:aws:secretsmanager:eu-west-1:123456789012:secret:owner" }]
    }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/mock" }
  }
  mock_resource "aws_cognito_user_pool" {
    defaults = { id = "eu-west-1_Mock12345" }
  }
  mock_resource "aws_lb" {
    defaults = { arn = "arn:aws:elasticloadbalancing:eu-west-1:123456789012:loadbalancer/app/mock/1" }
  }
  mock_resource "aws_lb_target_group" {
    defaults = { arn = "arn:aws:elasticloadbalancing:eu-west-1:123456789012:targetgroup/mock/1" }
  }
}

run "mock_model" {
  command = apply

  assert {
    condition     = !aws_db_instance.main.publicly_accessible && aws_db_instance.main.storage_encrypted
    error_message = "The database must be private and encrypted."
  }
  assert {
    condition     = aws_lb.app.internal
    error_message = "The ALB must be internal; CloudFront is the only way in."
  }
  assert {
    condition     = tolist(aws_cognito_user_pool_client.app.write_attributes) == tolist(["name"])
    error_message = "Users must not be able to write their own access attributes."
  }
  assert {
    condition     = alltrue([for s in aws_cognito_user_pool.main.schema : !s.mutable])
    error_message = "Access attributes must be immutable."
  }
  assert {
    condition     = !strcontains(aws_iam_role_policy.secrets["app"].policy, "secret:owner")
    error_message = "The app must not be able to read the database owner password."
  }
  assert {
    condition     = strcontains(aws_iam_role_policy.secrets["index"].policy, "secret:owner")
    error_message = "The indexer needs the owner password."
  }
  assert {
    condition     = length(aws_secretsmanager_secret.openai) == 0 && !strcontains(aws_ecs_task_definition.app.container_definitions, "OPENAI")
    error_message = "The mock run must not carry an OpenAI key."
  }
  assert {
    condition     = strcontains(aws_ecs_task_definition.app.container_definitions, "verify-full")
    error_message = "Database connections must verify the server certificate."
  }
  assert {
    condition     = aws_db_instance.main.skip_final_snapshot && !aws_db_instance.main.deletion_protection && aws_ecr_repository.app.force_delete
    error_message = "The stack must be destroyable in one step."
  }
  assert {
    condition     = length(aws_cognito_user.persona) == 8 && !contains(keys(aws_cognito_user.persona["u-admin"].attributes), "countries")
    error_message = "All personas are created and empty attributes are left out."
  }
}

run "openai_model" {
  command = apply
  variables { model = "gpt-6.1-terra" }
  assert {
    condition     = strcontains(aws_ecs_task_definition.app.container_definitions, "OPENAI_API_KEY") && strcontains(aws_ecs_task_definition.index.container_definitions, "OPENAI_API_KEY")
    error_message = "Both tasks need the OpenAI key for embeddings."
  }
}
