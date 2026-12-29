#!/usr/bin/env bash
# Bring the stack up. Shows the plan and asks before creating anything.
#   ./up.sh --plan                    plan only
#   ./up.sh                           mock model, no OpenAI spend
#   ./up.sh --model gpt-6.1-terra     real model; reads OPENAI_API_KEY from the repo's .env
# Safe to run again: it updates the running stack with the current code.
. "$(dirname "$0")/lib.sh"
MODEL=mock; PLAN_ONLY=0
while [ $# -gt 0 ]; do case "$1" in
  --plan) PLAN_ONLY=1; shift;;
  --model) MODEL=${2:?model name}; shift 2;;
  *) die "unknown option $1";; esac; done

ACCOUNT=$(account)
TAG=$(git -C "$ROOT" rev-parse --short HEAD)-$(date -u +%Y%m%d%H%M%S)
[ "$MODEL" = mock ] || grep -q '^OPENAI_API_KEY=.' "$ROOT/.env" || die "no OPENAI_API_KEY in .env"
terraform init -input=false >/dev/null
terraform plan -input=false -out="$RUN/up.tfplan" -var "account_id=$ACCOUNT" -var "image_tag=$TAG" -var "model=$MODEL"
[ $PLAN_ONLY = 1 ] && { rm -f "$RUN/up.tfplan"; exit 0; }
docker info >/dev/null 2>&1 || die "Docker is not running"
confirm "Create this in AWS account $ACCOUNT, eu-west-1 (model: $MODEL)? It costs money until ./down.sh."

[ -s "$RUN/started_at" ] || date -u +%s > "$RUN/started_at"
echo "If anything below fails, resources may be running: run ./down.sh"
terraform apply -input=false "$RUN/up.tfplan"; rm -f "$RUN/up.tfplan"
REPO=$(out ecr_repository); CLUSTER=$(out cluster); NET=$(out task_network)

echo "== image"
aws ecr get-login-password | docker login --username AWS --password-stdin "${REPO%%/*}" >/dev/null
docker buildx build --platform linux/arm64 --provenance=false -t "$REPO:$TAG" --push "$ROOT"

if [ "$MODEL" != mock ]; then
  echo "== OpenAI key -> Secrets Manager"
  SID=$(out openai_secret) python3 -c '
import json, os, sys
key = next(l.split("=", 1)[1].strip().strip("\"\x27") for l in open(sys.argv[1]) if l.startswith("OPENAI_API_KEY="))
print(json.dumps({"SecretId": os.environ["SID"], "SecretString": key}))' "$ROOT/.env" |
    aws secretsmanager put-secret-value --cli-input-json file:///dev/stdin >/dev/null
fi

echo "== schema and index"
TASK=$(aws ecs run-task --cluster "$CLUSTER" --task-definition "$(out index_task)" --launch-type FARGATE \
  --network-configuration "$NET" --query 'tasks[0].taskArn' --output text)
case "$TASK" in arn:*) ;; *) die "the index task did not start";; esac
aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$TASK"
CODE=$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$TASK" --query 'tasks[0].containers[0].exitCode' --output text)
[ "$CODE" = 0 ] || { aws logs tail "$(out log_group)" --since 15m --format short || true; die "index task failed (exit $CODE)"; }

echo "== synthetic users"
umask 077
python3 -c 'import secrets; print("Aa1" + secrets.token_urlsafe(24).replace("-", "x").replace("_", "y"))' > "$RUN/password"
POOL=$(out user_pool_id)
for u in $(out personas); do
  POOL=$POOL U=$u python3 -c '
import json, os, sys
print(json.dumps({"UserPoolId": os.environ["POOL"], "Username": os.environ["U"], "Password": open(sys.argv[1]).read().strip(), "Permanent": True}))' \
    "$RUN/password" | aws cognito-idp admin-set-user-password --cli-input-json file:///dev/stdin
done

echo "== app"
aws ecs update-service --cluster "$CLUSTER" --service "$(out service)" --task-definition "$(out app_task)" --desired-count 1 >/dev/null
aws ecs wait services-stable --cluster "$CLUSTER" --services "$(out service)"

echo "== smoke test"
python3 smoke.py --url "$(out url)" --client-id "$(out client_id)" --password-file "$RUN/password"
echo; echo "Up: $(out url)"
echo "Run ./down.sh when you are finished. Nothing stops this stack by itself."
