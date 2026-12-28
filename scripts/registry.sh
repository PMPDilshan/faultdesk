#!/usr/bin/env bash
# Usage: bash scripts/registry.sh list
#        bash scripts/registry.sh approve MODEL_PACKAGE_ARN "reason for approval"
set -euo pipefail
export AWS_PAGER=""; group="${PROJECT:-faultdesk}-models"
case "${1:-}" in
  list)
    aws sagemaker list-model-packages --model-package-group-name "$group" --sort-by CreationTime \
      --query 'ModelPackageSummaryList[].{Version:ModelPackageVersion,Approval:ModelApprovalStatus,Created:CreationTime,Arn:ModelPackageArn}' \
      --output table ;;
  approve)
    [[ -n "${2:-}" && -n "${3:-}" ]] || { echo "Give the ARN and a reason." >&2; exit 2; }
    report="$(aws sagemaker describe-model-package --model-package-name "$2" \
      --query ModelMetrics.ModelQuality.Statistics.S3Uri --output text)"
    echo "Evaluation report for this version:"; aws s3 cp "$report" - ; echo
    read -r -p "Approve this version? Type yes: " answer
    [[ "$answer" == yes ]] || { echo "Not approved."; exit 1; }
    aws sagemaker update-model-package --model-package-arn "$2" \
      --model-approval-status Approved --approval-description "$3" ;;
  *) echo "Usage: registry.sh list | approve ARN REASON" >&2; exit 2 ;;
esac
