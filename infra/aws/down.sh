#!/usr/bin/env bash
# Save the logs, destroy everything (Terraform asks first), then list anything left behind.
. "$(dirname "$0")/lib.sh"
ACCOUNT=$(account)
[ -n "$(terraform state list 2>/dev/null)" ] || { echo "No resources in the state."; exec ./check.sh; }
VPC=$(out vpc_id 2>/dev/null || true)
if LOGS=$(out log_group 2>/dev/null); then
  F="$RUN/logs-$(date -u +%Y%m%dT%H%M%SZ).txt"
  aws logs tail "$LOGS" --since 2d --format short > "$F" && echo "logs saved: $F" ||
    confirm "The logs, including the audit log, could not be saved. Destroy anyway?"
fi
terraform plan -destroy -input=false -out="$RUN/down.tfplan" -var "account_id=$ACCOUNT"
confirm "Destroy all of this in AWS account $ACCOUNT?"
if ! terraform apply -input=false "$RUN/down.tfplan"; then
  # CloudFront puts its own security group in our VPC, outside Terraform. If it is still there, the VPC cannot go.
  SG=""
  case "$VPC" in vpc-*) SG=$(aws ec2 describe-security-groups --filters "Name=vpc-id,Values=$VPC" \
    "Name=group-name,Values=CloudFront-VPCOrigins-Service-SG*" --query 'SecurityGroups[].GroupId' --output text);; esac
  [ -z "$SG" ] || { echo "removing CloudFront's leftover security group $SG"; for g in $SG; do aws ec2 delete-security-group --group-id "$g" || true; done; }
  echo "retrying"; terraform destroy -input=false -auto-approve -var "account_id=$ACCOUNT" ||
    die "destroy is INCOMPLETE and still costs money: wait a few minutes and run ./down.sh again"
fi
rm -f "$RUN/down.tfplan" "$RUN/password"
if [ -s "$RUN/started_at" ]; then
  python3 -c '
import sys, time
h = (time.time() - int(open(sys.argv[1]).read())) / 3600
print(f"stack was up {h:.2f} h; estimate from list prices: USD {h * 0.08:.2f} before VAT (see README.md)")' "$RUN/started_at" | tee -a "$RUN/runs.txt"
  rm -f "$RUN/started_at"
fi
exec ./check.sh
