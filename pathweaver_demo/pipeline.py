from __future__ import annotations

import platform
import random
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .io_utils import sha256_file, sha256_text, write_csv, write_json, write_jsonl
from .models import EvidenceRecord, FactRecord, GapRecord, PaperRecord
from .pdf_parser import enrich_papers_from_parsed_cache
from .profiles import load_profile


def _profile_or_default(profile: dict[str, Any] | None) -> dict[str, Any]:
    return profile if profile is not None else load_profile()[0]


def normalize_material(value: str, profile: dict[str, Any] | None = None) -> str:
    resolved_profile = _profile_or_default(profile)
    compact = re.sub(r"\s+", "", value).lower()
    aliases = {str(key).lower(): str(item) for key, item in resolved_profile["material_aliases"].items()}
    return aliases.get(compact, value.strip())


def normalize_unit(unit: str | None, profile: dict[str, Any] | None = None) -> str | None:
    if unit is None:
        return None
    resolved_profile = _profile_or_default(profile)
    mapping = {str(key).lower(): str(item) for key, item in resolved_profile["unit_aliases"].items()}
    return mapping.get(unit.strip().lower(), unit.strip())


def deduplicate(papers: list[PaperRecord]) -> tuple[list[PaperRecord], list[dict[str, Any]]]:
    by_key: dict[str, PaperRecord] = {}
    merge_counts: dict[str, int] = {}
    for paper in papers:
        title_key = re.sub(r"\W+", "", paper.title.lower())
        key = title_key or paper.doi.lower().strip() or paper.doc_id
        if key not in by_key:
            by_key[key] = paper
            merge_counts[key] = 1
            continue
        existing = by_key[key]
        merge_counts[key] += 1
        known_evidence = {str(item.get("evidence_id") or "") for item in existing.evidence}
        existing.evidence.extend(
            item for item in paper.evidence if str(item.get("evidence_id") or "") not in known_evidence
        )
        known_facts = {
            (str(item.get("subject")), str(item.get("predicate")), str(item.get("object")), str(item.get("evidence_id")))
            for item in existing.facts
        }
        existing.facts.extend(
            item
            for item in paper.facts
            if (str(item.get("subject")), str(item.get("predicate")), str(item.get("object")), str(item.get("evidence_id")))
            not in known_facts
        )
        existing.retrieval_score = max(existing.retrieval_score, paper.retrieval_score)
        existing.keywords = sorted(set(existing.keywords) | set(paper.keywords))
        if not existing.doi:
            existing.doi = paper.doi
        if not existing.source_url:
            existing.source_url = paper.source_url
        existing.raw["merged_hit_count"] = merge_counts[key]
    unique = list(by_key.values())
    rows: list[dict[str, Any]] = []
    for key, paper in by_key.items():
        merged = merge_counts[key]
        rows.append(
            {
                "doc_id": paper.doc_id,
                "title": paper.title,
                "doi": paper.doi,
                "retrieval_score": paper.retrieval_score,
                "decision": "pending",
                "reason": f"unique document; merged {merged} search hit(s)",
            }
        )
    return unique, rows


def screen(
    papers: list[PaperRecord],
    threshold: float,
    prior_rows: list[dict[str, Any]],
    profile: dict[str, Any] | None = None,
) -> tuple[list[PaperRecord], list[dict[str, Any]]]:
    row_by_id = {row["doc_id"]: row for row in prior_rows}
    included: list[PaperRecord] = []
    resolved_profile = _profile_or_default(profile)
    domain_terms = {str(term).lower() for term in resolved_profile["screening_terms"]}
    for paper in papers:
        row = row_by_id[paper.doc_id]
        searchable = " ".join([paper.title, paper.summary, *paper.keywords]).lower()
        term_hits = sorted(term for term in domain_terms if term in searchable)
        if paper.retrieval_score >= threshold and term_hits:
            included.append(paper)
            row["decision"] = "include"
            row["reason"] = f"{row['reason']}; score>=threshold; domain terms={','.join(term_hits)}"
        else:
            row["decision"] = "exclude"
            row["reason"] = "below relevance threshold or no domain term"
    return included, prior_rows


def extract_evidence_and_facts(
    papers: list[PaperRecord], profile: dict[str, Any] | None = None
) -> tuple[list[EvidenceRecord], list[FactRecord]]:
    resolved_profile = _profile_or_default(profile)
    evidence_records: list[EvidenceRecord] = []
    fact_records: list[FactRecord] = []
    evidence_ids: set[str] = set()
    for paper in papers:
        for item in paper.evidence:
            text = str(item.get("text") or "").strip()
            evidence_id = str(item.get("evidence_id") or "").strip()
            if not evidence_id or not text:
                continue
            evidence_ids.add(evidence_id)
            evidence_records.append(
                EvidenceRecord(
                    evidence_id=evidence_id,
                    doc_id=paper.doc_id,
                    title=paper.title,
                    source_url=paper.source_url,
                    locator=str(item.get("locator") or "unlocated"),
                    text=text,
                    evidence_kind=(
                        str(item.get("evidence_kind"))
                        if item.get("evidence_kind")
                        else ("sciverse_span" if paper.source_kind == "sciverse_api" else "curated_primary_excerpt")
                    ),
                    content_hash=sha256_text(text),
                )
            )
        for index, item in enumerate(paper.facts, 1):
            evidence_id = str(item.get("evidence_id") or "")
            if evidence_id not in evidence_ids:
                continue
            subject = str(item.get("subject") or "")
            fact_records.append(
                FactRecord(
                    fact_id=f"fact-{paper.doc_id}-{index}",
                    doc_id=paper.doc_id,
                    category=str(item.get("category") or "unknown"),
                    subject=subject,
                    predicate=str(item.get("predicate") or "unknown"),
                    object=item.get("object"),
                    unit=item.get("unit"),
                    conditions=item.get("conditions") or {},
                    evidence_id=evidence_id,
                    normalized_subject=normalize_material(subject, resolved_profile),
                    normalized_unit=normalize_unit(item.get("unit"), resolved_profile),
                )
            )
        if not paper.facts and paper.source_kind == "sciverse_api":
            fact_records.extend(_extract_sciverse_facts(paper, evidence_records, resolved_profile))
    return evidence_records, fact_records


def _extract_sciverse_facts(
    paper: PaperRecord, evidence: list[EvidenceRecord], profile: dict[str, Any] | None = None
) -> list[FactRecord]:
    """Conservative rule extraction: only explicit mentions in short evidence spans."""
    resolved_profile = _profile_or_default(profile)
    results: list[FactRecord] = []
    paper_evidence = [item for item in evidence if item.doc_id == paper.doc_id]
    seen: set[tuple[str, str, str]] = set()

    def add(category: str, subject: str, predicate: str, obj: str, evidence_id: str) -> None:
        key = (predicate, obj, "")
        if key in seen:
            return
        seen.add(key)
        results.append(
            FactRecord(
                fact_id=f"fact-{paper.doc_id}-rule-{len(results) + 1}",
                doc_id=paper.doc_id,
                category=category,
                subject=subject,
                predicate=predicate,
                object=obj,
                unit=None,
                conditions={"extraction": "deterministic_term_match", "verification": "pending_manual_review"},
                evidence_id=evidence_id,
                normalized_subject=normalize_material(subject, resolved_profile),
                normalized_unit=None,
            )
        )

    for item in paper_evidence:
        lowered = item.text.lower()
        subject = "材料体系【待人工规范化】"
        for rule in resolved_profile["subject_rules"]:
            if any(str(pattern).lower() in lowered for pattern in rule.get("patterns", [])):
                subject = str(rule["label"])
                break
        if subject != "材料体系【待人工规范化】":
            add("material_mention", subject, "文献片段明确提及", subject, item.evidence_id)
        for rule in resolved_profile["fact_rules"]:
            patterns = [str(pattern).lower() for pattern in rule.get("patterns", [])]
            excluded = [str(pattern).lower() for pattern in rule.get("exclude_patterns", [])]
            if patterns and any(pattern in lowered for pattern in patterns) and not any(
                pattern in lowered for pattern in excluded
            ):
                add(
                    str(rule.get("category") or "unknown"),
                    subject,
                    str(rule.get("predicate") or "文献片段明确提及"),
                    str(rule.get("object") or "【待人工规范化】"),
                    item.evidence_id,
                )
    return results


def generate_gap(
    papers: list[PaperRecord],
    evidence: list[EvidenceRecord],
    gate: float,
    profile: dict[str, Any] | None = None,
) -> list[GapRecord]:
    resolved_profile = _profile_or_default(profile)
    gap_config = resolved_profile["gap"]
    available_docs = {paper.doc_id for paper in papers}
    required = set(gap_config["required_doc_ids"])
    coverage = len(required & available_docs) / len(required)
    evidence_by_doc = {item.doc_id: item.evidence_id for item in evidence}
    support_ids = [evidence_by_doc[doc_id] for doc_id in sorted(required) if doc_id in evidence_by_doc]
    status = gap_config["status_when_passed"] if coverage >= gate else "insufficient_evidence"
    return [
        GapRecord(
            gap_id=gap_config["gap_id"],
            status=status,
            problem=gap_config["problem"],
            supporting_evidence_ids=support_ids,
            missing_or_conflicting_evidence=gap_config["missing_or_conflicting_evidence"],
            novelty_basis=gap_config["novelty_basis"],
            operability=gap_config["operability"],
            falsifiable_hypothesis=gap_config["falsifiable_hypothesis"],
            suggested_validation=gap_config["suggested_validation"],
            evidence_completeness=round(coverage, 3),
            score=None,
        )
    ]


def verify_gaps(gaps: list[GapRecord], evidence: list[EvidenceRecord], gate: float) -> list[dict[str, Any]]:
    evidence_ids = {item.evidence_id for item in evidence}
    results: list[dict[str, Any]] = []
    for gap in gaps:
        missing = [item for item in gap.supporting_evidence_ids if item not in evidence_ids]
        passed = not missing and gap.evidence_completeness >= gate
        results.append(
            {
                "gap_id": gap.gap_id,
                "passed": passed,
                "missing_evidence_ids": missing,
                "evidence_completeness": gap.evidence_completeness,
                "gate": gate,
            }
        )
    return results


def build_report(
    question: str,
    mode: str,
    papers: list[PaperRecord],
    facts: list[FactRecord],
    evidence: list[EvidenceRecord],
    gaps: list[GapRecord],
    verification: list[dict[str, Any]],
    profile: dict[str, Any] | None = None,
) -> str:
    resolved_profile = _profile_or_default(profile)
    citation_number = {paper.doc_id: index for index, paper in enumerate(papers, 1)}
    evidence_map = {item.evidence_id: item for item in evidence}
    lines = [
        f"# {resolved_profile['report_title']}",
        "",
        f"- 科学问题：{question}",
        f"- 运行模式：{mode}",
        f"- 领域配置：{resolved_profile['display_name']}（`{resolved_profile['profile_id']}`）",
        f"- 纳入文献：{len(papers)}",
        f"- 结构化事实：{len(facts)}",
        f"- 证据对象：{len(evidence)}",
        "",
        (
            "> 重要边界：这是最小闭环 Demo。离线种子与 Sciverse 有限结果仅用于流程验证，"
            "不能替代系统综述或领域查新。"
            if mode == "hybrid"
            else "> 重要边界：这是最小闭环 Demo。当前有限证据集不能替代系统综述或领域查新。"
        ),
        "",
        "## 1. 检索与筛选结果",
        "",
    ]
    for paper in papers:
        lines.append(f"- [{citation_number[paper.doc_id]}] {paper.title}（{paper.year or '年份未知'}），相关性分数 {paper.retrieval_score:.3f}。")
    lines.extend(["", "## 2. 结构化事实与跨文献综合", ""])
    for fact in facts:
        number = citation_number[fact.doc_id]
        value = fact.object
        if fact.normalized_unit:
            value = f"{value} {fact.normalized_unit}"
        review_tag = "【规则抽取，待人工复核】" if fact.conditions.get("verification") == "pending_manual_review" else ""
        lines.append(f"- {fact.normalized_subject} — {fact.predicate} — {value} [{number}]{review_tag}。")
    lines.extend(["", "## 3. 候选 Research Gap", ""])
    verification_map = {item["gap_id"]: item for item in verification}
    for gap in gaps:
        verified = verification_map[gap.gap_id]
        citations = sorted(
            {
                citation_number[evidence_map[evidence_id].doc_id]
                for evidence_id in gap.supporting_evidence_ids
                if evidence_id in evidence_map
            }
        )
        citation_text = "".join(f"[{number}]" for number in citations)
        lines.extend(
            [
                f"### {gap.gap_id}",
                "",
                f"- 状态：{gap.status}；证据门核验：{'通过' if verified['passed'] else '未通过'}。",
                f"- 问题描述：{gap.problem} {citation_text}",
                f"- 缺失或冲突证据：{gap.missing_or_conflicting_evidence}",
                f"- 新颖性边界：{gap.novelty_basis}",
                f"- 可操作性：{gap.operability}",
                f"- 可证伪假设：{gap.falsifiable_hypothesis}",
                f"- 建议验证：{gap.suggested_validation}",
                f"- 种子证据覆盖率：{gap.evidence_completeness:.2f}；综合评分：待领域专家评审。",
                "",
            ]
        )
    lines.extend(["## 4. 证据链", ""])
    for item in evidence:
        number = citation_number[item.doc_id]
        lines.append(f"- `{item.evidence_id}` → [{number}] {item.locator} → `{item.content_hash[:12]}`。")
    lines.extend(["", "## 5. 参考文献", ""])
    for paper in papers:
        number = citation_number[paper.doc_id]
        unique_authors: list[str] = []
        seen_authors: set[str] = set()
        for author in paper.authors:
            cleaned = str(author).strip()
            key = cleaned.casefold()
            if cleaned and key not in seen_authors:
                seen_authors.add(key)
                unique_authors.append(cleaned)
        authors = ", ".join(unique_authors[:6])
        if len(unique_authors) > 6:
            authors += ", et al"
        doi = f" DOI: {paper.doi}." if paper.doi else ""
        provenance = paper.source_url or f"Sciverse doc_id={paper.doc_id}"
        lines.append(f"[{number}] {authors}. {paper.title}. {paper.venue}, {paper.year or 'n.d.'}.{doi} {provenance}")
    return "\n".join(lines) + "\n"


def run_pipeline(
    *,
    question: str,
    mode: str,
    output_dir: Path,
    papers: list[PaperRecord],
    screening_threshold: float,
    evidence_gate: float,
    config_path: Path,
    corpus_path: Path | None,
    parsed_root: Path | None = None,
    profile: dict[str, Any] | None = None,
    profile_path: Path | None = None,
    random_seed: int = 20260811,
    pdf_max_chunks_per_paper: int = 3,
) -> dict[str, Any]:
    resolved_profile = _profile_or_default(profile)
    random.seed(random_seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)
    audit: list[dict[str, Any]] = []

    def log(node: str, status: str, **details: Any) -> None:
        audit.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "node": node,
                "status": status,
                "details": details,
            }
        )

    log("retrieval", "completed", mode=mode, candidates=len(papers))
    write_jsonl(output_dir / "search_results.jsonl", [paper.to_dict() for paper in papers])

    unique, screening_rows = deduplicate(papers)
    included, screening_rows = screen(unique, screening_threshold, screening_rows, resolved_profile)
    write_csv(
        output_dir / "screening.csv",
        screening_rows,
        ["doc_id", "title", "doi", "retrieval_score", "decision", "reason"],
    )
    log("deduplicate_and_screen", "completed", unique=len(unique), included=len(included))

    pdf_enrichment = enrich_papers_from_parsed_cache(
        included,
        parsed_root,
        max_chunks_per_paper=pdf_max_chunks_per_paper,
        evidence_terms=resolved_profile["evidence_terms"],
        comparison_terms=resolved_profile.get("comparison_terms") or [],
    )
    log("pdf_parse_cache_enrichment", "completed", **pdf_enrichment)

    evidence, facts = extract_evidence_and_facts(included, resolved_profile)
    write_jsonl(output_dir / "evidence.jsonl", [item.to_dict() for item in evidence])
    write_jsonl(output_dir / "normalized_facts.jsonl", [item.to_dict() for item in facts])
    log("extract_and_normalize", "completed", evidence=len(evidence), facts=len(facts))

    gaps = generate_gap(included, evidence, evidence_gate, resolved_profile)
    verification = verify_gaps(gaps, evidence, evidence_gate)
    write_json(output_dir / "gaps.json", [gap.to_dict() for gap in gaps])
    log("gap_generation", "completed", gaps=len(gaps))
    log("evidence_verification", "completed", results=verification)

    report = build_report(question, mode, included, facts, evidence, gaps, verification, resolved_profile)
    (output_dir / "report.md").write_text(report, encoding="utf-8")
    log("report_generation", "completed", report_sha256=sha256_text(report))
    write_jsonl(output_dir / "audit.jsonl", audit)

    limitations = list(
        dict.fromkeys(
            [
                (
                    "Offline seed corpus is curated and small; Sciverse retrieval is budget-limited; neither is a systematic review."
                    if mode == "hybrid"
                    else "The current evidence set is limited and is not a systematic review."
                ),
                "Sciverse rule-extracted facts require manual review before use as scientific claims.",
                "No LLM inference, NEB, ML-potential, or DFT result is claimed in the current Demo.",
                "PDF caches record the actual parser backend; pypdf fallback output must not be described as MinerU output.",
                *(resolved_profile.get("limitations") or []),
            ]
        )
    )
    manifest = {
        "project": "PathWeaver-Mat",
        "demo_version": "0.4.0",
        "started_at": started.isoformat(),
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "question": question,
        "mode": mode,
        "python": sys.version,
        "platform": platform.platform(),
        "config_path": str(config_path),
        "config_sha256": sha256_file(config_path),
        "profile_id": resolved_profile["profile_id"],
        "profile_name": resolved_profile["display_name"],
        "profile_path": str(profile_path) if profile_path else None,
        "profile_sha256": sha256_file(profile_path) if profile_path else None,
        "corpus_path": str(corpus_path) if corpus_path else None,
        "corpus_sha256": sha256_file(corpus_path) if corpus_path else None,
        "parsed_root": str(parsed_root) if parsed_root else None,
        "parameters": {
            "random_seed": random_seed,
            "screening_threshold": screening_threshold,
            "evidence_gate": evidence_gate,
            "pdf_max_chunks_per_paper": pdf_max_chunks_per_paper,
        },
        "pdf_enrichment": pdf_enrichment,
        "counts": {
            "retrieved": len(papers),
            "included": len(included),
            "evidence": len(evidence),
            "facts": len(facts),
            "gaps": len(gaps),
        },
        "limitations": limitations,
    }
    write_json(output_dir / "run_manifest.json", manifest)
    return manifest
