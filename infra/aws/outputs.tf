# Backstop only: AWS billing data lags by hours. The real limits are down.sh and the app's spend breaker.
resource "aws_budgets_budget" "guard" {
  count        = var.alert_email == "" ? 0 : 1
  name         = local.name
  budget_type  = "COST"
  limit_amount = "10"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  dynamic "notification" {
    for_each = [50, 100]
    content {
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      notification_type          = "ACTUAL"
      subscriber_email_addresses = [var.alert_email]
    }
  }
}

output "url" { value = "https://${aws_cloudfront_distribution.app.domain_name}" }
output "region" { value = var.region }
output "vpc_id" { value = aws_vpc.main.id }
output "ecr_repository" { value = aws_ecr_repository.app.repository_url }
output "cluster" { value = aws_ecs_cluster.main.name }
output "service" { value = aws_ecs_service.app.name }
output "app_task" { value = aws_ecs_task_definition.app.arn }
output "index_task" { value = aws_ecs_task_definition.index.arn }
output "log_group" { value = aws_cloudwatch_log_group.app.name }
output "user_pool_id" { value = aws_cognito_user_pool.main.id }
output "client_id" { value = aws_cognito_user_pool_client.app.id }
output "personas" { value = join(" ", sort(keys(local.users))) }
output "openai_secret" { value = one(aws_secretsmanager_secret.openai[*].arn) }
output "task_network" {
  value = "awsvpcConfiguration={subnets=[${join(",", aws_subnet.public[*].id)}],securityGroups=[${aws_security_group.app.id}],assignPublicIp=ENABLED}"
}
