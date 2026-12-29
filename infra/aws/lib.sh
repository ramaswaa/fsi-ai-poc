# Shared by up.sh, down.sh and check.sh.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
ROOT=$(cd ../.. && pwd); RUN=$PWD/.run
export AWS_REGION=eu-west-1 AWS_DEFAULT_REGION=eu-west-1 AWS_PAGER="" TF_IN_AUTOMATION=1
mkdir -p "$RUN"; chmod 700 "$RUN"
die() { echo "error: $*" >&2; exit 1; }
account() { aws sts get-caller-identity --query Account --output text 2>/dev/null || die "AWS credentials are missing or invalid (try: aws sts get-caller-identity)"; }
out() { terraform output -raw "$1"; }
confirm() { local a; read -r -p "$1 Type yes to continue: " a; [ "$a" = yes ] || die "stopped, nothing done"; }
