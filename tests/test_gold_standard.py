from __future__ import annotations

import sys
import unittest
from pathlib import Path


DEMO_ROOT = Path(__file__).resolve().parents[1]
GOLD_ROOT = DEMO_ROOT / "gold_standard"
if str(GOLD_ROOT) not in sys.path:
    sys.path.insert(0, str(GOLD_ROOT))

from evaluate_gold_set import evaluate_evidence, evaluate_facts, evaluate_retrieval


class GoldStandardEvaluationTest(unittest.TestCase):
    def test_unadjudicated_rows_do_not_create_metrics(self) -> None:
        result = evaluate_retrieval(
            [{
                "label_status": "pending",
                "adjudicated_label": "",
                "system_decision": "include",
                "retrieved_rank": "1",
            }]
        )
        self.assertEqual(result["status"], "insufficient_adjudicated_labels")
        self.assertIsNone(result["precision"])

    def test_partial_fact_counts_as_strict_error_not_missing_label(self) -> None:
        base = {
            "label_status": "adjudicated",
            "subject_correct": "yes",
            "predicate_correct": "yes",
            "object_correct": "yes",
            "unit_correct_or_na": "not_applicable",
            "conditions_correct_or_na": "yes",
            "evidence_entails_fact": "yes",
        }
        rows = [
            {**base, "adjudicated_verdict": "correct"},
            {**base, "adjudicated_verdict": "partial"},
            {**base, "adjudicated_verdict": "incorrect"},
        ]
        result = evaluate_facts(rows, [])
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["partial_count"], 1)
        self.assertAlmostEqual(result["candidate_precision_strict"], 1 / 3, places=6)

    def test_evidence_accuracy_requires_adjudicated_rows(self) -> None:
        rows = [
            {
                "label_status": "adjudicated",
                "evidence_kind": "pdf_fulltext_span",
                "adjudicated_locator_correct": "yes",
                "adjudicated_excerpt_supported": "yes",
                "adjudicated_page_correct_or_na": "no",
            }
        ]
        result = evaluate_evidence(rows)
        self.assertEqual(result["locator_accuracy"], 1.0)
        self.assertEqual(result["pdf_page_accuracy"], 0.0)


if __name__ == "__main__":
    unittest.main()
