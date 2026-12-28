"""Local copy of the pipeline's registration gate. Exit 0 = may register, 3 = rejected.

Both this script and scripts/pipeline_definition.py read config/release-criteria.json,
so the local failure test and the cloud pipeline apply the same thresholds.
"""

import json
import sys
from pathlib import Path

CRITERIA = Path(__file__).resolve().parents[1] / "config/release-criteria.json"
CHECKS = {"macro_f1": "minimum_macro_f1", "security_recall": "minimum_security_recall"}


def failures(report, criteria):
    """A missing or non-numeric metric raises, so the gate fails closed."""
    problems = []
    for metric, key in CHECKS.items():
        value = float(report["metrics"][metric]["value"])
        if not value >= criteria[key]:
            problems.append(f"{metric}={value:.3f} is below {criteria[key]:.2f}")
    return problems


def main():
    report = json.loads(Path(sys.argv[1]).read_text())
    problems = failures(report, json.loads(CRITERIA.read_text()))
    if problems:
        print(f"GATE REJECTED {report['modelVersion']}: " + "; ".join(problems))
        print("Model is NOT registered.")
        sys.exit(3)
    print(f"GATE PASSED {report['modelVersion']}: eligible for registration as PendingManualApproval")


if __name__ == "__main__":
    main()
