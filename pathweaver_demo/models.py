from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class EvidenceRecord:
    evidence_id: str
    doc_id: str
    title: str
    source_url: str
    locator: str
    text: str
    evidence_kind: str
    content_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FactRecord:
    fact_id: str
    doc_id: str
    category: str
    subject: str
    predicate: str
    object: Any
    unit: str | None
    conditions: dict[str, Any]
    evidence_id: str
    normalized_subject: str
    normalized_unit: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PaperRecord:
    doc_id: str
    title: str
    authors: list[str]
    year: int | None
    doi: str
    venue: str
    source_url: str
    source_kind: str
    license_note: str
    keywords: list[str]
    summary: str
    evidence: list[dict[str, Any]] = field(default_factory=list)
    facts: list[dict[str, Any]] = field(default_factory=list)
    retrieval_score: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GapRecord:
    gap_id: str
    status: str
    problem: str
    supporting_evidence_ids: list[str]
    missing_or_conflicting_evidence: str
    novelty_basis: str
    operability: str
    falsifiable_hypothesis: str
    suggested_validation: str
    evidence_completeness: float
    score: float | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
