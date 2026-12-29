#!/usr/bin/env bash
# Read-only: list anything of this project still in the account. Exit 1 if something is left.
. "$(dirname "$0")/lib.sh"
account >/dev/null
LEFT=0
report() { if [ -n "$2" ] && [ "$2" != None ]; then echo "LEFT  $1: $2"; LEFT=1; else echo "ok    $1"; fi; }
Q="[?contains(@, 'larkspur-poc')]"
v=$(aws ec2 describe-vpcs --filters Name=tag:Project,Values=larkspur-poc --query 'Vpcs[].VpcId' --output text); report "VPC" "$v"
v=$(aws rds describe-db-instances --query "DBInstances[].DBInstanceIdentifier | $Q" --output text); report "database" "$v"
v=$(aws rds describe-db-snapshots --snapshot-type manual --query "DBSnapshots[].DBInstanceIdentifier | $Q" --output text); report "database snapshots" "$v"
v=$(aws elbv2 describe-load-balancers --query "LoadBalancers[].LoadBalancerName | $Q" --output text); report "load balancer" "$v"
v=$(aws ecs list-clusters --query "clusterArns | $Q" --output text); report "ECS cluster" "$v"
v=$(aws ecr describe-repositories --query "repositories[].repositoryName | $Q" --output text); report "image repository" "$v"
v=$(aws cloudfront list-distributions --query "DistributionList.Items[?contains(Comment, 'larkspur-poc')].Id" --output text); report "CloudFront" "$v"
v=$(aws secretsmanager list-secrets --query "SecretList[].Name | $Q" --output text); report "secrets" "$v"
v=$(aws cognito-idp list-user-pools --max-results 60 --query "UserPools[].Name | $Q" --output text); report "user pool" "$v"
v=$(aws logs describe-log-groups --log-group-name-prefix /larkspur-poc --query 'logGroups[].logGroupName' --output text); report "logs" "$v"
v=$(aws iam list-roles --query "Roles[].RoleName | $Q" --output text); report "IAM roles" "$v"
[ $LEFT = 0 ] && echo "Nothing left." || { echo "Something is left: see above."; exit 1; }
