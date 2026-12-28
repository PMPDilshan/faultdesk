#!/usr/bin/env bash
# Deploy the ticket API, Lambda and guardrail.
# Usage: bash scripts/deploy-app.sh [BEDROCK_MODEL_ID]
# Passing a model ID that does not exist is the live dependency-failure demo.
set -euo pipefail
cd "$(dirname "$0")/.."
project="${PROJECT:-faultdesk}"; export AWS_PAGER=""
model="${1:-global.anthropic.claude-haiku-4-5-20251001-v1:0}"
bucket="$(aws cloudformation describe-stacks --stack-name "$project-platform" \
  --query "Stacks[0].Outputs[?OutputKey=='ArtifactBucket'].OutputValue | [0]" --output text)"
packaged="$(mktemp)"; trap 'rm -f "$packaged"' EXIT
find src/app -name __pycache__ -prune -exec rm -rf {} +
aws cloudformation package --template-file infra/app.yaml --s3-bucket "$bucket" --s3-prefix app \
  --output-template-file "$packaged" >/dev/null
aws cloudformation deploy --template-file "$packaged" --stack-name "$project-app" \
  --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset \
  --parameter-overrides "Project=$project" "BedrockModelId=$model"
echo "Bedrock model: $model"
aws cloudformation describe-stacks --stack-name "$project-app" --query 'Stacks[0].Outputs' --output table
