#!/usr/bin/env bash
# Build both images, push them to ECR and output digest-pinned references. Used by train.yml.
set -euo pipefail
cd "$(dirname "$0")/.."
version="$1"; project="${PROJECT:-faultdesk}"; export AWS_PAGER=""
uri="$(aws cloudformation describe-stacks --stack-name "$project-platform" \
  --query "Stacks[0].Outputs[?OutputKey=='ImageRepositoryUri'].OutputValue | [0]" --output text)"
aws ecr get-login-password | docker login --username AWS --password-stdin "${uri%%/*}" >&2

publish() {
  # SageMaker needs a Docker v2 manifest, so OCI media types and attestations are off (from the workshop).
  docker buildx build --platform linux/amd64 --provenance=false --sbom=false --target "$1" \
    --tag "$uri:$1-$version" --output type=registry,oci-mediatypes=false . >&2
  local digest
  digest="$(aws ecr describe-images --repository-name "${uri#*/}" --image-ids "imageTag=$1-$version" \
    --query 'imageDetails[0].imageDigest' --output text)"
  [[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo "No digest for $1" >&2; return 1; }
  echo "$uri@$digest"
}
training="$(publish training)"
serving="$(publish serving)"
printf 'version=%s\ntraining=%s\nserving=%s\n' "$version" "$training" "$serving" | tee -a "${GITHUB_OUTPUT:-/dev/null}"
