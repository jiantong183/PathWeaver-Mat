from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any


DEFAULT_INPUT = Path(__file__).resolve().parent / "annotations"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "metrics.json"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None


def f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None or precision + recall == 0:
        return None
    return round(2 * precision * recall / (precision + recall), 6)


def binary(value: str) -> bool | None:
    lowered = value.strip().lower()
    if lowered in {"yes", "true", "1", "correct", "relevant", "partially_relevant"}:
        return True
    if lowered in {"no", "false", "0", "incorrect", "not_relevant"}:
        return False
    return None


def evaluate_retrieval(rows: list[dict[str, str]]) -> dict[str, Any]:
    adjudicated = [row for row in rows if row["label_status"].strip().lower() == "adjudicated"]
    uncertain_count = sum(row["adjudicated_label"].strip().lower() == "uncertain" for row in adjudicated)
    labeled = [(row, binary(row["adjudicated_label"])) for row in adjudicated]
    labeled = [(row, label) for row, label in labeled if label is not None]
    tp = sum(row["system_decision"] == "include" and label for row, label in labeled)
    fp = sum(row["system_decision"] == "include" and not label for row, label in labeled)
    fn = sum(row["system_decision"] != "include" and label for row, label in labeled)
    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    ranked = sorted(labeled, key=lambda item: int(item[0]["retrieved_rank"]))

    def ndcg_at(k: int) -> float | None:
        gains = [1 if label else 0 for _, label in ranked[:k]]
        if not gains:
            return None
        dcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(gains))
        ideal = sorted((1 if label else 0 for _, label in ranked), reverse=True)[:k]
        idcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(ideal))
        return round(dcg / idcg, 6) if idcg else None

    return {
        "pool_size": len(rows),
        "adjudicated_count": len(labeled),
        "adjudicated_coverage": ratio(len(labeled), len(rows)),
        "uncertain_count": uncertain_count,
        "status": "ready" if len(adjudicated) == len(rows) and rows and not uncertain_count else "insufficient_adjudicated_labels",
        "precision": precision,
        "recall": recall,
        "f1": f1(precision, recall),
        "ndcg_at_5": ndcg_at(5),
        "ndcg_at_10": ndcg_at(10),
        "note": "Recall/nDCG are provisional until the complete pooled candidate set is adjudicated.",
    }


def evaluate_facts(rows: list[dict[str, str]], missing_rows: list[dict[str, str]]) -> dict[str, Any]:
    adjudicated = [row for row in rows if row["label_status"].strip().lower() == "adjudicated"]
    verdicts = [
        (row, row["adjudicated_verdict"].strip().lower())
        for row in adjudicated
        if row["adjudicated_verdict"].strip().lower() in {"correct", "partial", "incorrect"}
    ]
    correct = sum(verdict == "correct" for _, verdict in verdicts)
    partial = sum(verdict == "partial" for _, verdict in verdicts)
    incorrect = sum(verdict == "incorrect" for _, verdict in verdicts)
    uncertain_count = sum(row["adjudicated_verdict"].strip().lower() == "uncertain" for row in adjudicated)
    precision = ratio(correct, len(verdicts))
    missing = [row for row in missing_rows if row["label_status"].strip().lower() == "adjudicated"]
    recall = ratio(correct, correct + len(missing)) if len(verdicts) == len(rows) and rows else None
    field_names = [
        "subject_correct", "predicate_correct", "object_correct", "unit_correct_or_na",
        "conditions_correct_or_na", "evidence_entails_fact"
    ]
    field_accuracy: dict[str, float | None] = {}
    for field in field_names:
        values = [binary(row[field]) for row, _ in verdicts]
        valid = [value for value in values if value is not None]
        field_accuracy[field] = ratio(sum(valid), len(valid))
    return {
        "candidate_count": len(rows),
        "adjudicated_candidate_count": len(verdicts),
        "adjudicated_coverage": ratio(len(adjudicated), len(rows)),
        "correct_count": correct,
        "partial_count": partial,
        "incorrect_count": incorrect,
        "uncertain_count": uncertain_count,
        "candidate_precision_strict": precision,
        "missing_gold_fact_count": len(missing),
        "recall": recall,
        "f1": f1(precision, recall),
        "field_accuracy": field_accuracy,
        "status": "ready" if len(adjudicated) == len(rows) and rows and not uncertain_count else "insufficient_adjudicated_labels",
        "note": "Recall/F1 remain unavailable until every candidate is adjudicated and missing facts are exhaustively added.",
    }


def evaluate_evidence(rows: list[dict[str, str]]) -> dict[str, Any]:
    adjudicated = [row for row in rows if row["label_status"].strip().lower() == "adjudicated"]

    def accuracy(field: str, subset: list[dict[str, str]]) -> float | None:
        values = [binary(row[field]) for row in subset]
        valid = [value for value in values if value is not None]
        return ratio(sum(valid), len(valid))

    pdf_rows = [row for row in adjudicated if row["evidence_kind"] == "pdf_fulltext_span"]
    return {
        "evidence_count": len(rows),
        "adjudicated_count": len(adjudicated),
        "adjudicated_coverage": ratio(len(adjudicated), len(rows)),
        "locator_accuracy": accuracy("adjudicated_locator_correct", adjudicated),
        "excerpt_support_accuracy": accuracy("adjudicated_excerpt_supported", adjudicated),
        "pdf_page_accuracy": accuracy("adjudicated_page_correct_or_na", pdf_rows),
        "pdf_adjudicated_count": len(pdf_rows),
        "status": "ready" if len(adjudicated) == len(rows) and rows else "insufficient_adjudicated_labels",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate adjudicated PathWeaver-Mat gold labels")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    input_dir = args.input.resolve()
    result = {
        "schema_version": "0.1",
        "retrieval": evaluate_retrieval(read_csv(input_dir / "retrieval_annotations.csv")),
        "facts": evaluate_facts(
            read_csv(input_dir / "fact_annotations.csv"),
            read_csv(input_dir / "missing_fact_annotations.csv"),
        ),
        "evidence": evaluate_evidence(read_csv(input_dir / "evidence_annotations.csv")),
        "truthfulness_guard": "No metric may be reported as a measured system result unless status=ready and sample counts are shown.",
    }
    args.output.resolve().write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
