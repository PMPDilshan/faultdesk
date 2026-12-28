"""One deterministic, stratified split shared by training and evaluation."""

import csv
import random

from sklearn.model_selection import train_test_split

LABELS = ("billing", "line_fault", "router_hardware", "security")


def load(path):
    with open(path, newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    unknown = {row["label"] for row in rows} - set(LABELS)
    if unknown:
        raise ValueError(f"unknown labels in dataset: {sorted(unknown)}")
    return [row["text"] for row in rows], [row["label"] for row in rows]


def split(path):
    texts, labels = load(path)
    return train_test_split(texts, labels, test_size=0.25, random_state=42, stratify=labels)


def corrupt(labels, seed=7):
    """Shuffle training labels to simulate a broken labelling job (failure test only)."""
    shuffled = list(labels)
    random.Random(seed).shuffle(shuffled)
    return shuffled
