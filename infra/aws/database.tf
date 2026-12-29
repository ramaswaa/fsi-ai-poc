resource "aws_db_subnet_group" "main" {
  name_prefix = "${local.name}-"
  subnet_ids  = aws_subnet.private[*].id
}

# Synthetic data that the indexer rebuilds from the repo, so: no backups, no final snapshot, no protection.
resource "aws_db_instance" "main" {
  identifier_prefix           = "${local.name}-"
  engine                      = "postgres"
  engine_version              = "17"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  storage_type                = "gp3"
  storage_encrypted           = true
  db_name                     = "larkspur"
  username                    = "larkspur_owner"
  manage_master_user_password = true # RDS creates and keeps it in Secrets Manager; never in Terraform state
  db_subnet_group_name        = aws_db_subnet_group.main.name
  vpc_security_group_ids      = [aws_security_group.db.id]
  publicly_accessible         = false
  multi_az                    = false
  backup_retention_period     = 0
  skip_final_snapshot         = true
  delete_automated_backups    = true
  deletion_protection         = false
  apply_immediately           = true
}

# ---------------------------------------------------------------- secrets
ephemeral "random_password" "app_db" {
  length  = 40
  special = false
}

resource "aws_secretsmanager_secret" "app_db" {
  name_prefix             = "${local.name}/app-db-"
  description             = "Password of the read-only larkspur_app database role"
  recovery_window_in_days = 0
}

resource "aws_secretsmanager_secret_version" "app_db" {
  secret_id                = aws_secretsmanager_secret.app_db.id
  secret_string_wo         = ephemeral.random_password.app_db.result
  secret_string_wo_version = 1
}

# Created empty; up.sh writes the key from .env straight to Secrets Manager, so Terraform never sees it.
resource "aws_secretsmanager_secret" "openai" {
  count                   = local.openai ? 1 : 0
  name_prefix             = "${local.name}/openai-"
  description             = "OPENAI_API_KEY"
  recovery_window_in_days = 0
}
