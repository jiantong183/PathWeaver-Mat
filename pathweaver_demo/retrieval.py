from __future__ import annotations

import html
import json
import math
import os
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .io_utils import read_jsonl, sha256_text
from .models import PaperRecord


TOKEN_RE = re.compile(r"[A-Za-z0-9+_.-]+|[\u4e00-\u9fff]+")

DEFAULT_EVIDENCE_TERMS = (
    "lgps",
    "li10gep2s12",
    "concerted",
    "ci-neb",
    "neb",
    "migration",
    "diffusion",
    "transport",
    "machine learning",
    "molecular dynamics",
)


def _tokens(text: str) -> set[str]:
    return {token.lower() for token in TOKEN_RE.findall(text) if len(token) > 1}


def expand_query(question: str, expansion: dict[str, list[str]]) -> str:
    additions: list[str] = []
    lowered = question.lower()
    for trigger, values in expansion.items():
        if trigger.lower() in lowered:
            additions.extend(values)
    return " ".join([question, *additions])


def compact_evidence(
    text: str,
    max_words: int = 24,
    max_cjk_chars: int = 80,
    evidence_terms: list[str] | tuple[str, ...] | None = None,
) -> str:
    """Return a short, relevant excerpt while retaining the Sciverse locator separately."""
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip()
    if not cleaned:
        return ""
    sentences = re.split(r"(?<=[.!?。！？])\s+", cleaned)
    terms = tuple(term.lower() for term in (evidence_terms or DEFAULT_EVIDENCE_TERMS))
    selected = next(
        (sentence for sentence in sentences if any(term in sentence.lower() for term in terms)),
        sentences[0],
    )
    if re.search(r"[\u4e00-\u9fff]", selected) and len(selected.split()) <= 2:
        return selected[:max_cjk_chars].rstrip() + ("…" if len(selected) > max_cjk_chars else "")
    words = selected.split()
    return " ".join(words[:max_words]).rstrip() + ("…" if len(words) > max_words else "")


def _keywords_from_text(
    text: str, evidence_terms: list[str] | tuple[str, ...] | None = None
) -> list[str]:
    lowered = text.lower()
    return [term for term in (evidence_terms or DEFAULT_EVIDENCE_TERMS) if term.lower() in lowered]


def _sanitized_hit(hit: dict[str, Any]) -> dict[str, Any]:
    """Keep metadata and hashes, but do not persist full abstract/chunk copies."""
    sanitized: dict[str, Any] = {}
    for key, value in hit.items():
        if key in {"chunk", "abstract"}:
            content = str(value or "")
            sanitized[f"{key}_length"] = len(content)
            sanitized[f"{key}_sha256"] = sha256_text(content) if content else ""
        else:
            sanitized[key] = value
    return sanitized


class OfflineRetriever:
    def __init__(self, corpus_path: Path, expansion: dict[str, list[str]]):
        self.corpus_path = corpus_path
        self.expansion = expansion

    def search(self, question: str, top_k: int) -> list[PaperRecord]:
        query = expand_query(question, self.expansion)
        query_tokens = _tokens(query)
        papers: list[PaperRecord] = []
        for raw in read_jsonl(self.corpus_path):
            searchable = " ".join(
                [raw.get("title", ""), raw.get("summary", ""), " ".join(raw.get("keywords", []))]
            )
            doc_tokens = _tokens(searchable)
            overlap = query_tokens & doc_tokens
            score = len(overlap) / math.sqrt(max(1, len(query_tokens) * len(doc_tokens)))
            papers.append(PaperRecord(**raw, retrieval_score=round(score, 6)))
        papers.sort(key=lambda paper: (-paper.retrieval_score, -(paper.year or 0), paper.title))
        return papers[:top_k]


class SciverseClient:
    def __init__(self, token: str | None = None, base_url: str | None = None, timeout: int = 30):
        self.token = token or os.environ.get("SCIVERSE_API_TOKEN", "")
        self.base_url = (base_url or os.environ.get("SCIVERSE_API_BASE") or "https://api.sciverse.space").rstrip("/")
        self.timeout = timeout
        if not self.token or self.token == "replace_with_your_token":
            raise ValueError("SCIVERSE_API_TOKEN is missing. Put it in demo/.env; do not paste it into chat or logs.")

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "PathWeaver-Mat-Demo/0.1",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(f"Sciverse HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Sciverse connection failed: {exc.reason}") from exc

    def agentic_search(self, question: str, top_k: int = 10) -> dict[str, Any]:
        if not 1 <= top_k <= 100:
            raise ValueError("Sciverse top_k must be between 1 and 100")
        return self._request("POST", "/agentic-search", {"query": question, "top_k": top_k})

    def read_content(self, doc_id: str, offset: int = 0, limit: int = 2000) -> dict[str, Any]:
        from urllib.parse import urlencode

        query = urlencode({"doc_id": doc_id, "offset": offset, "limit": limit})
        return self._request("GET", f"/content?{query}")

    def search_as_papers(
        self,
        question: str,
        top_k: int,
        evidence_terms: list[str] | tuple[str, ...] | None = None,
    ) -> list[PaperRecord]:
        data = self.agentic_search(question, top_k=top_k)
        papers: list[PaperRecord] = []
        for index, hit in enumerate(data.get("hits") or []):
            title = re.sub(
                r"<[^>]+>",
                "",
                html.unescape(str(hit.get("title") or hit.get("name") or f"Sciverse hit {index + 1}")),
            )
            doc_id = str(hit.get("doc_id") or hit.get("id") or f"sciverse-{index + 1}")
            full_chunk = hit.get("chunk") or hit.get("text") or hit.get("snippet") or hit.get("content") or ""
            abstract = hit.get("abstract") or ""
            snippet = compact_evidence(full_chunk, evidence_terms=evidence_terms)
            offset = hit.get("offset", 0)
            chunk_id = str(hit.get("chunk_id") or "")
            evidence_id = f"ev-{chunk_id or f'{doc_id}-{offset}'}"
            raw_authors = hit.get("authors") or hit.get("author") or []
            if isinstance(raw_authors, str):
                raw_authors = [raw_authors]
            source = hit.get("url") or hit.get("source_url") or hit.get("source") or ""
            source_url = source if str(source).startswith(("http://", "https://")) else ""
            locator_parts = [f"offset={offset}"]
            if hit.get("page_no") is not None:
                locator_parts.insert(0, f"page={hit['page_no']}")
            if chunk_id:
                locator_parts.append(f"chunk_id={chunk_id}")
            combined_text = " ".join([str(title), str(abstract), str(full_chunk), str(hit.get("primary_topic") or "")])
            papers.append(
                PaperRecord(
                    doc_id=doc_id,
                    title=title,
                    authors=list(raw_authors),
                    year=hit.get("year") or hit.get("publication_published_year"),
                    doi=hit.get("doi") or "",
                    venue=hit.get("venue") or hit.get("publication_venue_name_unified") or "",
                    source_url=source_url,
                    source_kind="sciverse_api",
                    license_note="Metadata/evidence returned by Sciverse; downstream reuse depends on source rights.",
                    keywords=_keywords_from_text(combined_text, evidence_terms=evidence_terms),
                    summary=compact_evidence(abstract, evidence_terms=evidence_terms) or snippet,
                    evidence=[{"evidence_id": evidence_id, "locator": "; ".join(locator_parts), "text": snippet}],
                    facts=[],
                    retrieval_score=float(hit.get("score") or hit.get("similarity") or 0.0),
                    raw=_sanitized_hit(hit),
                )
            )
        return papers
