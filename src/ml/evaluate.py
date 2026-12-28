"""Score a packaged model on the held-out tickets and write evaluation.json."""

import argparse
import json
import tarfile
from pathlib import Path

import joblib
from sklearn.metrics import accuracy_score, classification_report

from dataset import LABELS, split


def member(archive, name):
    for item in archive.getmembers():
        if item.isfile() and item.name.removeprefix("./") == name:
            return archive.extractfile(item)
    raise ValueError(f"missing {name} in model archive")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()

    with tarfile.open(args.model, "r:gz") as archive:
        with member(archive, "ticket_classifier.joblib") as handle:
            model = joblib.load(handle)
        with member(archive, "model-version.txt") as handle:
            version = handle.read().decode().strip()

    _, texts, _, labels = split(args.data)
    predicted = model.predict(texts)
    report = classification_report(labels, predicted, labels=LABELS, output_dict=True, zero_division=0)
    result = {
        "modelVersion": version,
        "testCount": len(labels),
        "metrics": {
            "accuracy": {"value": float(accuracy_score(labels, predicted))},
            "macro_f1": {"value": float(report["macro avg"]["f1-score"])},
            "security_recall": {"value": float(report["security"]["recall"])},
        },
        "perClass": {
            label: {key: float(report[label][key]) for key in ("precision", "recall", "support")}
            for label in LABELS
        },
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
