# Larkspur on AWS (ephemeral)

One Terraform module for eu-west-1. Bring it up, demo, take it down the same day. Synthetic data only.

```
user --HTTPS--> CloudFront --> internal ALB --> Fargate app --> RDS Postgres 17 (pgvector, RLS)
                                                   |--> OpenAI, Cognito keys (HTTPS out)
```

## Use it
```bash
./up.sh --plan                   # plan only, creates nothing
./up.sh                          # mock model, no OpenAI spend; asks before creating
./up.sh --model gpt-6.1-terra    # real model, key read from the repo's .env
./down.sh                        # saves logs, asks, destroys, lists leftovers
./check.sh                       # read-only: is anything left?
terraform test                   # offline checks with a mocked AWS provider (after terraform init)
```
Needs Terraform >= 1.11, Docker, the AWS CLI and working credentials. **Nothing stops the stack by itself.**
CloudFront and RDS are slow to create and delete; AWS says a VPC origin alone can take up to 15 minutes.

## Cost per hour (AWS price list for eu-west-1, published December 2026, before VAT)
| Item | USD per hour |
|---|---|
| RDS db.t4g.micro | 0.0170 |
| RDS storage, 20 GB gp3 ($0.127 per GB-month) | 0.0035 |
| Fargate ARM, 0.5 vCPU + 1 GB | 0.0198 |
| Application Load Balancer + 1 capacity unit | 0.0332 |
| Public IPv4 address of the app task | 0.0050 |
| 3 secrets ($0.40 per month each) | 0.0016 |
| **Total** | **about 0.08** |

An estimate, not a bill. Not in the table because the price was not checked: CloudFront, Cognito, CloudWatch and
image storage, all with very little use here. OpenAI calls are extra.

## Security choices
- The database and the ALB have no public address. The app task has a public IP for outbound calls only (this
  avoids a NAT gateway); its security group accepts traffic from the ALB alone.
- Access attributes (countries, teams, authority, clearance) come from the Cognito ID token. They are immutable, and
  the app client may not write them. The smoke test tries to raise a user's clearance and expects a refusal.
- The app connects as a read-only database role. Only the one-off index task can read the owner password.
- Passwords and the OpenAI key never enter Terraform state. The database connection verifies the server certificate.

## Known gaps (fine for a demo, not for production)
- HTTP between CloudFront, the ALB and the task, inside AWS. End-to-end TLS needs a domain and a certificate.
- Password sign-in for synthetic users; production would use hosted login with PKCE, MFA and the customer's IdP.
- One task, one availability zone for the database, no backups, no WAF, no autoscaling, local Terraform state.
- The audit log goes to the container and CloudWatch, not to write-once storage. A new task starts a new hash chain.
- No tracing backend on AWS yet; traces exist only in the local stack.
