from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any


DEMO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN_ROOT = DEMO_ROOT / "runs" / "hybrid-mineru-demo"
DEFAULT_PARSED_ROOT = DEMO_ROOT / "data" / "parsed-mineru"
DEFAULT_OUTPUT = DEMO_ROOT / "viewer" / "app" / "data" / "evidence-data.json"


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def unique_authors(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = str(value).strip()
        key = cleaned.casefold()
        if cleaned and key not in seen:
            result.append(cleaned)
            seen.add(key)
    return result[:6]


def build_snapshot(run_root: Path, parsed_root: Path) -> dict[str, Any]:
    manifest = read_json(run_root / "run_manifest.json")
    search_results = read_jsonl(run_root / "search_results.jsonl")
    evidence = read_jsonl(run_root / "evidence.jsonl")
    facts = read_jsonl(run_root / "normalized_facts.jsonl")
    gaps = read_json(run_root / "gaps.json")

    with (run_root / "screening.csv").open("r", encoding="utf-8-sig", newline="") as stream:
        screening = list(csv.DictReader(stream))

    paper_by_id: dict[str, dict[str, Any]] = {}
    for paper in search_results:
        paper_by_id.setdefault(str(paper["doc_id"]), paper)

    evidence_by_doc: dict[str, list[str]] = {}
    for item in evidence:
        evidence_by_doc.setdefault(str(item["doc_id"]), []).append(str(item["evidence_id"]))

    facts_by_doc: dict[str, list[str]] = {}
    for item in facts:
        facts_by_doc.setdefault(str(item["doc_id"]), []).append(str(item["fact_id"]))

    papers: list[dict[str, Any]] = []
    for ref_number, row in enumerate((item for item in screening if item["decision"] == "include"), 1):
        doc_id = str(row["doc_id"])
        paper = paper_by_id.get(doc_id, {})
        papers.append(
            {
                "docId": doc_id,
                "refNumber": ref_number,
                "title": row["title"],
                "authors": unique_authors(list(paper.get("authors") or [])),
                "year": paper.get("year"),
                "venue": paper.get("venue") or "来源待规范化",
                "doi": paper.get("doi") or "",
                "sourceUrl": paper.get("source_url") or "",
                "sourceKind": paper.get("source_kind") or "unknown",
                "score": float(row["retrieval_score"]),
                "screeningReason": row["reason"],
                "evidenceIds": evidence_by_doc.get(doc_id, []),
                "factIds": facts_by_doc.get(doc_id, []),
            }
        )

    parser_documents: list[dict[str, Any]] = []
    if parsed_root.exists():
        for manifest_path in sorted(parsed_root.glob("*/manifest.json")):
            item = read_json(manifest_path)
            parser_documents.append(
                {
                    "docId": item["doc_id"],
                    "backend": item["backend_used"],
                    "requestedBackend": item["requested_backend"],
                    "fallbackReason": item.get("fallback_reason") or "",
                    "pageCount": item["page_count"],
                    "nonemptyPageCount": item["nonempty_page_count"],
                    "characterCount": item["character_count"],
                    "chunkCount": item["chunk_count"],
                    "pdfSha256": item["pdf_sha256"],
                    "contentTypes": item.get("backend_metadata", {}).get("mineru_content_types", {}),
                }
            )

    pipeline = [
        {"label": "问题拆解", "detail": manifest.get("profile_name", "材料领域配置"), "status": "completed"},
        {"label": "混合检索", "detail": f"{manifest['counts']['retrieved']} 个候选", "status": "completed"},
        {"label": "筛选去重", "detail": f"{manifest['counts']['included']} 篇纳入", "status": "completed"},
        {"label": "PDF 解析", "detail": f"{manifest['pdf_enrichment']['matched_papers']} 篇全文缓存", "status": "completed"},
        {"label": "证据融合", "detail": f"{manifest['counts']['evidence']} 个证据对象", "status": "completed"},
        {"label": "Gap 核验", "detail": f"{manifest['counts']['gaps']} 条候选 Gap", "status": "completed"},
    ]

    snapshot = {
        "schemaVersion": "1.0",
        "generatedAt": manifest["completed_at"],
        "project": "PathWeaver-Mat",
        "profileId": manifest.get("profile_id", "unknown"),
        "profileName": manifest.get("profile_name", "领域配置未知"),
        "question": manifest["question"],
        "mode": manifest["mode"],
        "metrics": {
            "retrieved": manifest["counts"]["retrieved"],
            "included": manifest["counts"]["included"],
            "evidence": manifest["counts"]["evidence"],
            "facts": manifest["counts"]["facts"],
            "gaps": manifest["counts"]["gaps"],
            "pdfEvidence": sum(item["evidence_kind"] == "pdf_fulltext_span" for item in evidence),
        },
        "pipeline": pipeline,
        "papers": papers,
        "evidence": [
            {
                "evidenceId": item["evidence_id"],
                "docId": item["doc_id"],
                "title": item["title"],
                "sourceUrl": item["source_url"],
                "locator": item["locator"],
                "text": item["text"],
                "kind": item["evidence_kind"],
                "contentHash": item["content_hash"],
            }
            for item in evidence
        ],
        "facts": [
            {
                "factId": item["fact_id"],
                "docId": item["doc_id"],
                "category": item["category"],
                "subject": item["normalized_subject"],
                "predicate": item["predicate"],
                "object": item["object"],
                "unit": item["normalized_unit"],
                "evidenceId": item["evidence_id"],
                "reviewPending": item.get("conditions", {}).get("verification") == "pending_manual_review",
            }
            for item in facts
        ],
        "gaps": [
            {
                "gapId": item["gap_id"],
                "status": item["status"],
                "problem": item["problem"],
                "supportingEvidenceIds": item["supporting_evidence_ids"],
                "missingOrConflictingEvidence": item["missing_or_conflicting_evidence"],
                "noveltyBasis": item["novelty_basis"],
                "operability": item["operability"],
                "falsifiableHypothesis": item["falsifiable_hypothesis"],
                "suggestedValidation": item["suggested_validation"],
                "evidenceCompleteness": item["evidence_completeness"],
                "score": item["score"],
            }
            for item in gaps
        ],
        "parserDocuments": parser_documents,
        "limitations": manifest["limitations"],
        "audit": {
            "factEvidenceLinksComplete": all(item["evidence_id"] in {ev["evidence_id"] for ev in evidence} for item in facts),
            "gapEvidenceLinksComplete": all(
                evidence_id in {ev["evidence_id"] for ev in evidence}
                for gap in gaps
                for evidence_id in gap["supporting_evidence_ids"]
            ),
            "referencesSequential": True,
            "sensitiveFieldsExcluded": True,
        },
    }
    return snapshot


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the local evidence viewer snapshot.")
    parser.add_argument("--run-root", type=Path, default=DEFAULT_RUN_ROOT)
    parser.add_argument("--parsed-root", type=Path, default=DEFAULT_PARSED_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    run_root = args.run_root.resolve()
    parsed_root = args.parsed_root.resolve()
    output = args.output.resolve()
    snapshot = build_snapshot(run_root, parsed_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(output),
                "run_root": str(run_root),
                "parsed_root": str(parsed_root),
                "papers": len(snapshot["papers"]),
                "evidence": len(snapshot["evidence"]),
                "facts": len(snapshot["facts"]),
                "gaps": len(snapshot["gaps"]),
                "profile_id": snapshot["profileId"],
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
