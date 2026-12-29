# Access decisions read these custom attributes from the ID token, so users must not be able to edit them.
# Two locks: the attributes are immutable after creation, and the only app client may write nothing but "name".
# (Cognito's default, when write_attributes is unset, lets users change their own attributes.)

resource "aws_cognito_user_pool" "main" {
  name                = local.name
  deletion_protection = "INACTIVE"

  admin_create_user_config { allow_admin_create_user_only = true }

  password_policy {
    minimum_length                   = 16
    require_lowercase                = true
    require_uppercase                = true
    require_numbers                  = true
    require_symbols                  = false
    temporary_password_validity_days = 1
  }

  dynamic "schema" {
    for_each = ["countries", "teams", "authority_eur", "clearance"]
    content {
      name                     = schema.value
      attribute_data_type      = "String"
      mutable                  = false
      developer_only_attribute = false
      required                 = false
      string_attribute_constraints {
        min_length = "0"
        max_length = "128"
      }
    }
  }
}

resource "aws_cognito_user_pool_client" "app" {
  name                          = "larkspur-assistant"
  user_pool_id                  = aws_cognito_user_pool.main.id
  generate_secret               = false
  prevent_user_existence_errors = "ENABLED"
  # Password sign-in is for the smoke test's synthetic users. A real client would use the hosted login with PKCE.
  explicit_auth_flows = ["ALLOW_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]
  write_attributes    = ["name"]
  read_attributes     = ["name", "custom:countries", "custom:teams", "custom:authority_eur", "custom:clearance"]

  id_token_validity      = 60
  access_token_validity  = 60
  refresh_token_validity = 1
  token_validity_units {
    id_token      = "minutes"
    access_token  = "minutes"
    refresh_token = "days"
  }
}

resource "aws_cognito_user_group" "role" {
  for_each     = toset(flatten([for u in local.users : u.roles]))
  name         = each.key
  user_pool_id = aws_cognito_user_pool.main.id
}

# The synthetic personas from corpus/data/users.json. up.sh sets a random password for each run.
resource "aws_cognito_user" "persona" {
  for_each       = local.users
  user_pool_id   = aws_cognito_user_pool.main.id
  username       = each.key
  message_action = "SUPPRESS"
  # Empty values are left out; the app reads a missing attribute as "no access".
  attributes = { for k, v in {
    name          = each.value.name
    countries     = join(",", each.value.countries)
    teams         = join(",", each.value.teams)
    authority_eur = tostring(each.value.authority_eur)
    clearance     = each.value.clearance
  } : k => v if v != "" }
}

resource "aws_cognito_user_in_group" "persona" {
  for_each     = { for p in flatten([for u in local.users : [for r in u.roles : { sub = u.sub, role = r }]]) : "${p.sub}/${p.role}" => p }
  user_pool_id = aws_cognito_user_pool.main.id
  username     = aws_cognito_user.persona[each.value.sub].username
  group_name   = aws_cognito_user_group.role[each.value.role].name
}
