#!/usr/bin/env bash
# Train, package, evaluate and gate two candidates locally: one good, one with corrupted labels.
set -euo pipefail
cd "$(dirname "$0")/.."
work="$(mktemp -d)"; trap 'rm -rf "$work"' EXIT

candidate() { # version corrupt?
  echo; echo "=== Candidate $1 (corrupted labels: $2) ==="
  MODEL_VERSION="$1" CORRUPT_LABELS="$2" MODEL_DIR="$work/$1" python3 src/ml/train.py
  tar -czf "$work/$1.tar.gz" -C "$work/$1" .
  python3 src/ml/evaluate.py --model "$work/$1.tar.gz" --data data/tickets.csv --report "$work/$1.json"
  python3 scripts/gate.py "$work/$1.json"
}

(candidate good-local false)
status=0; (candidate bad-local true) || status=$?
echo
[[ "$status" == 3 ]] || { echo "TEST FAILED: the bad model was not rejected (exit $status)"; exit 1; }
echo "TEST PASSED: good model accepted, bad model rejected before registration"
