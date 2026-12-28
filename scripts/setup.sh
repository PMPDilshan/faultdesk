#!/usr/bin/env bash
# One-time setup, run by the account owner in AWS CloudShell. No Docker needed.
# Usage: bash scripts/setup.sh OWNER/REPO
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "${1:-}" =~ ^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$ ]] || { echo "Usage: bash scripts/setup.sh OWNER/REPO" >&2; exit 2; }
repo="$1"; project="${PROJECT:-faultdesk}"; export AWS_PAGER=""
: "${AWS_REGION:?Set AWS_REGION, for example us-east-1}"; export AWS_DEFAULT_REGION="$AWS_REGION"
account="$(aws sts get-caller-identity --query Account --output text)"
echo "Account $account, Region $AWS_REGION, project $project"

# GitHub adds numeric IDs to the OIDC subject of repositories created after 15 July 2026.
# OIDC_SUBJECT can be set to override this, for example for an older or private repository.
if [[ -z "${OIDC_SUBJECT:-}" ]]; then
  OIDC_SUBJECT="$(curl -fsS "https://api.github.com/repos/$repo" | python3 -c '
import json, sys
r = json.load(sys.stdin); o = r["owner"]
new = r["created_at"] > "2026-07-15T23:59:59Z"
owner = "{}@{}".format(o["login"], o["id"]) if new else o["login"]
name = "{}@{}".format(r["name"], r["id"]) if new else r["name"]
print(f"repo:{owner}/{name}:ref:refs/heads/main")')" || {
    echo "Could not read $repo from GitHub. For a private repository set OIDC_SUBJECT first (see README)." >&2; exit 1; }
fi
echo "Trusting GitHub subject: $OIDC_SUBJECT"

provider="arn:aws:iam::$account:oidc-provider/token.actions.githubusercontent.com"
if ! aws iam get-open-id-connect-provider --open-id-connect-provider-arn "$provider" >/dev/null 2>&1; then
  aws iam create-open-id-connect-provider --url https://token.actions.githubusercontent.com \
    --client-id-list sts.amazonaws.com >/dev/null
fi

aws cloudformation deploy --template-file infra/platform.yaml --stack-name "$project-platform" \
  --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset \
  --parameter-overrides "Project=$project" "GitHubOidcSubject=$OIDC_SUBJECT"
bash scripts/deploy-app.sh

output() { aws cloudformation describe-stacks --stack-name "$project-platform" \
  --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue | [0]" --output text; }
cat <<TXT

Add these in GitHub: Settings > Secrets and variables > Actions > Variables
  AWS_REGION           $AWS_REGION
  AWS_TRAIN_ROLE_ARN   $(output GitHubTrainRoleArn)
  AWS_DEPLOY_ROLE_ARN  $(output GitHubDeployRoleArn)
TXT
