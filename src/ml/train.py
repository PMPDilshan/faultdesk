"""Train the ticket classifier. Runs unchanged on a laptop and as a SageMaker training job."""

import os
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from dataset import corrupt, split


def main():
    data = Path(os.environ.get("DATA_PATH", "data/tickets.csv"))
    model_dir = Path(os.environ.get("MODEL_DIR", "artifacts/model"))
    version = os.environ["MODEL_VERSION"]

    texts, _, labels, _ = split(data)
    if os.environ.get("CORRUPT_LABELS", "false") == "true":
        print("WARNING: training on shuffled labels (failure test)")
        labels = corrupt(labels)

    model = Pipeline([
        # Chosen by 5-fold cross-validation on the training split only (docs/evidence/model-selection.md).
        ("features", FeatureUnion([
            ("words", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
            ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
        ])),
        ("classifier", LogisticRegression(C=10, max_iter=1000, random_state=42)),
    ])
    model.fit(texts, labels)

    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_dir / "ticket_classifier.joblib")
    (model_dir / "model-version.txt").write_text(version + "\n", encoding="utf-8")
    print(f"trained version={version} on {len(texts)} tickets")


if __name__ == "__main__":
    main()
