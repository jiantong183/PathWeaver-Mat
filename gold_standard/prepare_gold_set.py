from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


DEMO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_ROOT = DEMO_ROOT / "runs" / "hybrid-mineru-demo"
DEFAULT_OUTPUT = Path(__file__).resolve().parent / "annotations"


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
    )


def build_retrieval_rows(run_root: Path) -> list[dict[str, Any]]:
    papers = read_jsonl(run_root / "search_results.jsonl")
    first_by_doc: dict[str, dict[str, Any]] = {}
    for paper in papers:
        first_by_doc.setdefault(str(paper["doc_id"]), paper)
    with (run_root / "screening.csv").open("r", encoding="utf-8-sig", newline="") as stream:
        screening = list(csv.DictReader(stream))
    rows: list[dict[str, Any]] = []
    for rank, item in enumerate(screening, 1):
        paper = first_by_doc.get(str(item["doc_id"]), {})
        rows.append(
            {
                "query_id": "q-solid-electrolyte-001",
                "profile_id": "solid_electrolyte_ion_migration",
                "doc_id": item["doc_id"],
                "retrieved_rank": rank,
                "title": item["title"],
                "year": paper.get("year") or "",
                "doi": paper.get("doi") or "",
                "source_url": paper.get("source_url") or "",
                "system_score": item["retrieval_score"],
                "system_decision": item["decision"],
                "system_reason": item["reason"],
                "reviewer_a_label": "",
                "reviewer_a_reason": "",
                "reviewer_b_label": "",
                "reviewer_b_reason": "",
                "adjudicated_label": "",
                "adjudication_reason": "",
                "reviewer_a": "",
                "reviewer_b": "",
                "adjudicator": "",
                "label_status": "pending",
                "notes": "",
            }
        )
    return rows


def build_fact_rows(run_root: Path) -> list[dict[str, Any]]:
    facts = read_jsonl(run_root / "normalized_facts.jsonl")
    evidence = {item["evidence_id"]: item for item in read_jsonl(run_root / "evidence.jsonl")}
    rows: list[dict[str, Any]] = []
    for fact in facts:
        ev = evidence.get(fact["evidence_id"], {})
        rows.append(
            {
                "fact_id": fact["fact_id"],
                "doc_id": fact["doc_id"],
                "category": fact["category"],
                "subject": fact["normalized_subject"],
                "predicate": fact["predicate"],
                "object": json.dumps(fact["object"], ensure_ascii=False) if not isinstance(fact["object"], str) else fact["object"],
                "unit": fact.get("normalized_unit") or "",
                "conditions_json": json.dumps(fact.get("conditions") or {}, ensure_ascii=False, sort_keys=True),
                "evidence_id": fact["evidence_id"],
                "evidence_locator": ev.get("locator") or "",
                "evidence_text": ev.get("text") or "",
                "source_url": ev.get("source_url") or "",
                "system_review_pending": bool((fact.get("conditions") or {}).get("verification") == "pending_manual_review"),
                "reviewer_a_verdict": "",
                "reviewer_a_reason": "",
                "reviewer_b_verdict": "",
                "reviewer_b_reason": "",
                "adjudicated_verdict": "",
                "subject_correct": "",
                "predicate_correct": "",
                "object_correct": "",
                "unit_correct_or_na": "",
                "conditions_correct_or_na": "",
                "evidence_entails_fact": "",
                "adjudication_reason": "",
                "reviewer_a": "",
                "reviewer_b": "",
                "adjudicator": "",
                "label_status": "pending",
                "notes": "",
            }
        )
    return rows


def build_evidence_rows(run_root: Path) -> list[dict[str, Any]]:
    evidence = read_jsonl(run_root / "evidence.jsonl")
    fact_links: dict[str, list[str]] = {}
    for fact in read_jsonl(run_root / "normalized_facts.jsonl"):
        fact_links.setdefault(fact["evidence_id"], []).append(fact["fact_id"])
    rows: list[dict[str, Any]] = []
    for item in evidence:
        rows.append(
            {
                "evidence_id": item["evidence_id"],
                "doc_id": item["doc_id"],
                "title": item["title"],
                "evidence_kind": item["evidence_kind"],
                "locator": item["locator"],
                "excerpt": item["text"],
                "content_hash": item["content_hash"],
                "source_url": item["source_url"],
                "linked_fact_ids": ";".join(fact_links.get(item["evidence_id"], [])),
                "reviewer_a_locator_correct": "",
                "reviewer_a_excerpt_supported": "",
                "reviewer_a_page_correct_or_na": "",
                "reviewer_a_reason": "",
                "reviewer_b_locator_correct": "",
                "reviewer_b_excerpt_supported": "",
                "reviewer_b_page_correct_or_na": "",
                "reviewer_b_reason": "",
                "adjudicated_locator_correct": "",
                "adjudicated_excerpt_supported": "",
                "adjudicated_page_correct_or_na": "",
                "adjudication_reason": "",
                "reviewer_a": "",
                "reviewer_b": "",
                "adjudicator": "",
                "label_status": "pending",
                "notes": "",
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare PathWeaver-Mat gold-standard annotation pools")
    parser.add_argument("--run-root", type=Path, default=DEFAULT_RUN_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    run_root = args.run_root.resolve()
    output = args.output.resolve()
    manifest = read_json(run_root / "run_manifest.json")
    retrieval = build_retrieval_rows(run_root)
    facts = build_fact_rows(run_root)
    evidence = build_evidence_rows(run_root)
    missing_fields = [
        "missing_fact_id", "doc_id", "category", "subject", "predicate", "object", "unit",
        "conditions_json", "evidence_id", "evidence_locator", "evidence_text", "source_url",
        "reviewer", "adjudicator", "label_status", "notes"
    ]
    datasets = {
        "retrieval_annotations": retrieval,
        "fact_annotations": facts,
        "evidence_annotations": evidence,
        "missing_fact_annotations": [],
    }
    fields = {
        "retrieval_annotations": list(retrieval[0]),
        "fact_annotations": list(facts[0]),
        "evidence_annotations": list(evidence[0]),
        "missing_fact_annotations": missing_fields,
    }
    for name, rows in datasets.items():
        write_csv(output / f"{name}.csv", rows, fields[name])
        write_jsonl(output / f"{name}.jsonl", rows)
    metadata = {
        "schema_version": "0.1",
        "source_run": str(run_root),
        "profile_id": manifest.get("profile_id"),
        "profile_sha256": manifest.get("profile_sha256"),
        "config_sha256": manifest.get("config_sha256"),
        "corpus_sha256": manifest.get("corpus_sha256"),
        "counts": {name: len(rows) for name, rows in datasets.items()},
        "metric_policy": "Only label_status=adjudicated is scored; system prelabels never count as gold.",
    }
    (output / "gold_set_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

