#!/usr/bin/env bash
# Train and serve in the same containers that SageMaker runs. Needs Docker (GitHub runners have it).
set -euo pipefail
cd "$(dirname "$0")/.."
work="$(mktemp -d)"; id=""
trap '[[ -z "$id" ]] || docker rm -f "$id" >/dev/null; rm -rf "$work" || true' EXIT
mkdir "$work/model"; chmod 777 "$work/model"
docker build -q --target training -t faultdesk:training .
docker build -q --target serving -t faultdesk:serving .
docker run --rm --network none -e MODEL_VERSION=container-test \
  -v "$PWD/data:/opt/ml/input/data/train:ro" -v "$work/model:/opt/ml/model" faultdesk:training
id="$(docker run -d -p 8080:8080 -v "$work/model:/opt/ml/model:ro" faultdesk:serving serve)"
for _ in $(seq 30); do curl -fs localhost:8080/ping >/dev/null && break; sleep 1; done
curl -fsS -H 'Content-Type: application/json' --data-binary @events/line-fault.json localhost:8080/invocations | tee "$work/out.json"; echo
grep -q '"modelVersion": "container-test"' "$work/out.json"
code="$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d '{}' localhost:8080/invocations)"
[[ "$code" == 400 ]] && echo "CONTAINER TEST PASSED"
