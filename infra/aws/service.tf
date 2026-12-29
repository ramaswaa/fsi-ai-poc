resource "aws_ecr_repository" "app" {
  name                 = local.name
  image_tag_mutability = "IMMUTABLE"
  force_delete         = true
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/${local.name}/app"
  retention_in_days = 7
}

resource "aws_ecs_cluster" "main" {
  name = local.name
}

# ---------------------------------------------------------------- IAM: the app cannot read the owner password
locals {
  assume_ecs = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
  owner_secret  = aws_db_instance.main.master_user_secret[0].secret_arn
  openai_secret = aws_secretsmanager_secret.openai[*].arn
  secrets_by_task = {
    app   = concat([aws_secretsmanager_secret.app_db.arn], local.openai_secret)
    index = concat([aws_secretsmanager_secret.app_db.arn, local.owner_secret], local.openai_secret)
  }
}

resource "aws_iam_role" "exec" {
  for_each           = toset(["app", "index"])
  name_prefix        = "${local.name}-${each.key}-"
  assume_role_policy = local.assume_ecs
}

resource "aws_iam_role_policy_attachment" "exec" {
  for_each   = aws_iam_role.exec
  role       = each.value.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "secrets" {
  for_each = aws_iam_role.exec
  name     = "read-own-secrets"
  role     = each.value.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = local.secrets_by_task[each.key] }]
  })
}

# ---------------------------------------------------------------- tasks (no task role: the code calls no AWS API)
locals {
  image      = "${aws_ecr_repository.app.repository_url}:${var.image_tag}"
  issuer     = "https://cognito-idp.${var.region}.amazonaws.com/${aws_cognito_user_pool.main.id}"
  openai_env = [for arn in local.openai_secret : { name = "OPENAI_API_KEY", valueFrom = arn }]
  # Host, user and password come from libpq's own PG* variables; the DSN only pins TLS.
  dsn = "sslmode=verify-full sslrootcert=/etc/ssl/rds-ca.pem"
  pg_env = [
    { name = "PGHOST", value = aws_db_instance.main.address },
    { name = "PGPORT", value = "5432" },
    { name = "PGDATABASE", value = aws_db_instance.main.db_name },
  ]
  container = {
    image     = local.image
    essential = true
    linuxParameters = {
      initProcessEnabled = true
      capabilities       = { drop = ["ALL"] }
    }
  }
  log = { for t in ["app", "index"] : t => {
    logDriver = "awslogs"
    options = {
      awslogs-group         = aws_cloudwatch_log_group.app.name
      awslogs-region        = var.region
      awslogs-stream-prefix = t
    }
  } }
}

resource "aws_ecs_task_definition" "app" {
  family                   = "${local.name}-app"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.exec["app"].arn
  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }
  container_definitions = jsonencode([merge(local.container, {
    name         = "app"
    portMappings = [{ containerPort = 8000, hostPort = 8000, protocol = "tcp" }]
    environment = concat(local.pg_env, [
      { name = "PGUSER", value = "larkspur_app" },
      { name = "LARKSPUR_PG_DSN", value = local.dsn },
      { name = "LARKSPUR_ENV", value = "aws-poc" },
      { name = "LARKSPUR_AS_OF", value = var.as_of },
      { name = "LARKSPUR_IDP", value = "cognito" },
      { name = "LARKSPUR_ISSUER", value = local.issuer },
      { name = "LARKSPUR_JWKS", value = "${local.issuer}/.well-known/jwks.json" },
      { name = "LARKSPUR_AUDIENCE", value = aws_cognito_user_pool_client.app.id },
      { name = "LARKSPUR_STORE", value = "pgvector" },
      { name = "LARKSPUR_MODEL", value = var.model },
      { name = "LARKSPUR_EMBEDDER", value = local.openai ? "openai" : "hash" },
      { name = "LARKSPUR_MIN_SCORE", value = local.openai ? "0.2" : "0.12" },
      { name = "LARKSPUR_RUN_CAP_EUR", value = tostring(var.run_cap_eur) },
      { name = "LARKSPUR_AUDIT_PATH", value = "/app/var/audit.jsonl" },
      { name = "LARKSPUR_AUDIT_STDOUT", value = "1" },
    ])
    secrets          = concat([{ name = "PGPASSWORD", valueFrom = aws_secretsmanager_secret.app_db.arn }], local.openai_env)
    logConfiguration = local.log["app"]
  })])
}

# One-off task: schema, app role password, embeddings. Run by up.sh before the app starts.
resource "aws_ecs_task_definition" "index" {
  family                   = "${local.name}-index"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.exec["index"].arn
  runtime_platform {
    cpu_architecture        = "ARM64"
    operating_system_family = "LINUX"
  }
  container_definitions = jsonencode([merge(local.container, {
    name = "index"
    command = ["/app/.venv/bin/python", "-m", "larkspur.index", "--replace",
    "--embedder", local.openai ? "openai" : "hash"]
    environment = concat(local.pg_env, [
      { name = "PGUSER", value = aws_db_instance.main.username },
      { name = "LARKSPUR_PG_OWNER_DSN", value = local.dsn },
    ])
    secrets = concat([
      { name = "PGPASSWORD", valueFrom = "${local.owner_secret}:password::" },
      { name = "LARKSPUR_APP_DB_PASSWORD", valueFrom = aws_secretsmanager_secret.app_db.arn },
    ], local.openai_env)
    logConfiguration = local.log["index"]
  })])
}

resource "aws_ecs_service" "app" {
  name                              = "app"
  cluster                           = aws_ecs_cluster.main.id
  task_definition                   = aws_ecs_task_definition.app.arn
  launch_type                       = "FARGATE"
  desired_count                     = 0 # up.sh starts it once the image, secrets and schema exist
  health_check_grace_period_seconds = 60
  deployment_circuit_breaker {
    enable   = true
    rollback = false
  }
  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.app.id]
    assign_public_ip = true
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.app.arn
    container_name   = "app"
    container_port   = 8000
  }
  lifecycle { ignore_changes = [desired_count, task_definition] }
  depends_on = [aws_lb_listener.http, aws_iam_role_policy.secrets, aws_iam_role_policy_attachment.exec]
}
