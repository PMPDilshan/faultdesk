#!/usr/bin/env bash
# Delete everything this project created. Capture your evidence first.
set -euo pipefail
export AWS_PAGER=""; project="${PROJECT:-faultdesk}"
aws sts get-caller-identity --query Account --output text
read -r -p "Delete all $project resources in this account? Type $project: " answer
[[ "$answer" == "$project" ]] || { echo "Cancelled."; exit 1; }

remove_stack() {
  echo "Deleting $1"; aws cloudformation delete-stack --stack-name "$1"
  aws cloudformation wait stack-delete-complete --stack-name "$1"
}
remove_stack "$project-endpoint"   # the hourly cost, so it goes first
remove_stack "$project-app"
aws sagemaker delete-pipeline --pipeline-name "$project-pipeline" \
  --client-request-token "teardown-$(date +%s)-$project-0000000000000000" >/dev/null 2>&1 || true
for arn in $(aws sagemaker list-model-packages --model-package-group-name "$project-models" \
    --query 'ModelPackageSummaryList[].ModelPackageArn' --output text 2>/dev/null || true); do
  aws sagemaker delete-model-package --model-package-name "$arn"
done
bucket="$(aws cloudformation describe-stacks --stack-name "$project-platform" \
  --query "Stacks[0].Outputs[?OutputKey=='ArtifactBucket'].OutputValue | [0]" --output text 2>/dev/null || true)"
if [[ -n "$bucket" && "$bucket" != None ]]; then aws s3 rm "s3://$bucket" --recursive --only-show-errors; fi
remove_stack "$project-platform"
echo "Remaining $project endpoints (should be empty):"
aws sagemaker list-endpoints --name-contains "$project" --query 'Endpoints[].EndpointName'
