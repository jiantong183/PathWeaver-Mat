from __future__ import annotations

import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .io_utils import read_jsonl, sha256_file, sha256_text, write_json, write_jsonl
from .models import PaperRecord


UNNUMBERED_HEADING_RE = re.compile(
    r"^(?:abstract|introduction|background|method(?:s|ology)?|results?|discussion|conclusion(?:s)?|references|appendix(?:\s+[A-Z])?)$",
    re.IGNORECASE,
)
NUMBERED_HEADING_RE = re.compile(r"^\d+(?:\.\d+)*\s+[A-Za-z][A-Za-z0-9 /&()\-]{2,80}$")
ROMAN_HEADING_RE = re.compile(r"^[IVXLCDM]+\.?\s+[A-Za-z][A-Za-z0-9 /&()\-]{2,80}$")
DEFAULT_PDF_EVIDENCE_TERMS = (
    "transition path",
    "normalizing flow",
    "pathflow",
    "minimum energy path",
    "idpp",
    "linear interpolation",
    "nudged elastic band",
    "neb",
    "migration",
    "diffusion",
    "lgps",
)

MINERU_TEXT_FIELDS = {
    "text": ("text",),
    "aside_text": ("text",),
    "equation": ("text",),
    "image": ("image_caption", "image_footnote"),
    "chart": ("chart_caption", "chart_footnote", "content"),
    "table": ("table_caption", "table_body", "table_footnote"),
    "list": ("list_items",),
    "page_number": (),
    "footer": (),
}


def _version(distribution: str) -> str:
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return "not-installed"


def _clean_text(text: str) -> str:
    text = str(text or "").replace("\x00", "")
    text = re.sub(r"<latexit\b[^>]*>.*?</latexit>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _detect_heading(text: str, previous: str) -> str:
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if 2 <= len(line) <= 90 and (
            UNNUMBERED_HEADING_RE.fullmatch(line)
            or NUMBERED_HEADING_RE.fullmatch(line)
            or ROMAN_HEADING_RE.fullmatch(line)
        ):
            return line
    return previous


def _pages_with_sections(page_texts: list[str]) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    section = "front matter"
    for page_no, raw_text in enumerate(page_texts, 1):
        text = _clean_text(raw_text)
        section = _detect_heading(text, section)
        pages.append(
            {
                "page_no": page_no,
                "section": section,
                "text": text,
                "char_count": len(text),
                "content_hash": sha256_text(text),
            }
        )
    return pages


def _chunk_pages(doc_id: str, pages: list[dict[str, Any]], chunk_words: int, overlap_words: int) -> list[dict[str, Any]]:
    if chunk_words <= overlap_words:
        raise ValueError("chunk_words must be greater than overlap_words")
    chunks: list[dict[str, Any]] = []
    for page in pages:
        words = re.findall(r"\S+", page["text"])
        if not words:
            continue
        start = 0
        page_index = 0
        while start < len(words):
            selected = words[start : start + chunk_words]
            text = " ".join(selected)
            content_hash = sha256_text(text)
            chunk_id = sha256_text(f"{doc_id}|{page['page_no']}|{page_index}|{content_hash}")
            chunks.append(
                {
                    "chunk_id": chunk_id,
                    "doc_id": doc_id,
                    "page_start": page["page_no"],
                    "page_end": page["page_no"],
                    "section": page["section"],
                    "text": text,
                    "word_count": len(selected),
                    "char_count": len(text),
                    "content_hash": content_hash,
                    "parser_locator": f"page={page['page_no']}; page_chunk={page_index}",
                }
            )
            if start + chunk_words >= len(words):
                break
            start += chunk_words - overlap_words
            page_index += 1
    return chunks


def _extract_with_pypdf(pdf_path: Path) -> tuple[list[str], dict[str, Any]]:
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    page_texts = [(page.extract_text() or "") for page in reader.pages]
    return page_texts, {"pypdf_version": _version("pypdf"), "encrypted": bool(reader.is_encrypted)}


def _mineru_command() -> tuple[list[str], str]:
    """Resolve MinerU without assuming its console-script launcher is portable.

    On Windows, a virtual environment under a non-ASCII path can produce a
    ``mineru.exe`` launcher that starts child processes from that original
    path.  FastText cannot open its bundled model from such a path.  Running
    MinerU as a Python module preserves an ASCII ``sys.executable`` supplied by
    the Windows wrapper in ``scripts/run_mineru_demo.ps1``.
    """
    python_override = os.getenv("PATHWEAVER_MINERU_PYTHON", "").strip()
    if python_override:
        python_path = Path(python_override)
        if not python_path.exists():
            raise FileNotFoundError(f"PATHWEAVER_MINERU_PYTHON not found: {python_path}")
        return [str(python_path), "-c", "from mineru.cli.client import main; main()"], str(python_path)

    if _version("mineru") != "not-installed":
        return [sys.executable, "-c", "from mineru.cli.client import main; main()"], sys.executable

    executable = shutil.which("mineru")
    if executable:
        return [executable], executable
    raise FileNotFoundError(
        "MinerU is not installed in the current Python environment and no mineru executable was found"
    )


def _flatten_mineru_text(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, (list, tuple)):
        flattened: list[str] = []
        for item in value:
            flattened.extend(_flatten_mineru_text(item))
        return flattened
    if isinstance(value, dict):
        for key in ("text", "content", "caption"):
            if key in value:
                return _flatten_mineru_text(value[key])
        return []
    return [str(value)]


def _page_texts_from_mineru_records(records: Any) -> tuple[list[str], dict[str, int]]:
    if not isinstance(records, list):
        return [], {}
    by_page: dict[int, list[str]] = {}
    content_types: Counter[str] = Counter()
    last_page = 0
    for item in records:
        if not isinstance(item, dict):
            continue
        page_index = int(item.get("page_idx", item.get("page_no", 0)) or 0)
        page_no = page_index + 1
        last_page = max(last_page, page_no)
        content_type = str(item.get("type") or "unknown")
        content_types[content_type] += 1
        pieces: list[str] = []
        for field in MINERU_TEXT_FIELDS.get(content_type, ("text", "content")):
            pieces.extend(_flatten_mineru_text(item.get(field)))
        cleaned = [piece.strip() for piece in pieces if piece.strip()]
        if cleaned:
            by_page.setdefault(page_no, []).extend(cleaned)
    if not last_page:
        return [], dict(content_types)
    return ["\n\n".join(by_page.get(page, [])) for page in range(1, last_page + 1)], dict(content_types)


def _load_mineru_content_list(content_list: Path) -> tuple[list[str], dict[str, int]]:
    records = json.loads(content_list.read_text(encoding="utf-8"))
    return _page_texts_from_mineru_records(records)


def _reusable_mineru_content_list(pdf_path: Path, raw_output_dir: Path) -> Path | None:
    content_lists = sorted(raw_output_dir.rglob("*content_list.json"))
    if not content_lists:
        return None
    source_hash = sha256_file(pdf_path)
    prior_manifest_path = raw_output_dir.parent / "manifest.json"
    if prior_manifest_path.exists():
        try:
            prior_manifest = json.loads(prior_manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            prior_manifest = {}
        if (
            prior_manifest.get("pdf_sha256") == source_hash
            and prior_manifest.get("backend_used") == "mineru"
            and not prior_manifest.get("fallback_reason")
        ):
            return content_lists[0]

    origin_pdfs = sorted(raw_output_dir.rglob("*_origin.pdf"))
    if not any(sha256_file(origin_pdf) == source_hash for origin_pdf in origin_pdfs):
        return None
    return content_lists[0]


def _extract_with_mineru(pdf_path: Path, raw_output_dir: Path) -> tuple[list[str], dict[str, Any]]:
    command_prefix, executable = _mineru_command()
    executable_record = str(Path(executable).resolve()) if Path(executable).exists() else executable
    raw_output_dir.mkdir(parents=True, exist_ok=True)
    reusable_content_list = _reusable_mineru_content_list(pdf_path, raw_output_dir)
    if reusable_content_list:
        page_texts, content_types = _load_mineru_content_list(reusable_content_list)
        if page_texts:
            return page_texts, {
                "mineru_executable": executable_record,
                "mineru_content_list": str(reusable_content_list.resolve()),
                "mineru_content_types": content_types,
                "mineru_cache_reused": True,
            }

    command = command_prefix + ["-p", str(pdf_path), "-o", str(raw_output_dir), "-b", "pipeline"]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=1800, check=False)
    if completed.returncode != 0:
        stderr = completed.stderr.strip()[-2000:]
        raise RuntimeError(f"MinerU failed with exit code {completed.returncode}: {stderr}")

    content_lists = sorted(raw_output_dir.rglob("*content_list.json"))
    if content_lists:
        page_texts, content_types = _load_mineru_content_list(content_lists[0])
        if page_texts:
            return page_texts, {
                "mineru_executable": executable_record,
                "mineru_content_list": str(content_lists[0].resolve()),
                "mineru_content_types": content_types,
                "mineru_cache_reused": False,
            }

    markdown_files = sorted(raw_output_dir.rglob("*.md"))
    if markdown_files:
        return [markdown_files[0].read_text(encoding="utf-8")], {
            "mineru_executable": executable_record,
            "mineru_markdown": str(markdown_files[0].resolve()),
            "page_mapping_warning": "MinerU content_list not found; markdown stored as one logical page.",
        }
    raise RuntimeError("MinerU completed but no content_list.json or Markdown output was found")


def parse_pdf(
    *,
    pdf_path: Path,
    doc_id: str,
    output_root: Path,
    backend: str = "auto",
    source_url: str = "",
    license_note: str = "",
    chunk_words: int = 180,
    overlap_words: int = 30,
) -> dict[str, Any]:
    if backend not in {"auto", "mineru", "pypdf"}:
        raise ValueError("backend must be auto, mineru, or pypdf")
    if not pdf_path.exists():
        raise FileNotFoundError(pdf_path)

    output_dir = output_root / doc_id
    output_dir.mkdir(parents=True, exist_ok=True)
    requested_backend = backend
    backend_used = backend
    fallback_reason = ""
    backend_metadata: dict[str, Any]
    if backend in {"auto", "mineru"}:
        try:
            page_texts, backend_metadata = _extract_with_mineru(pdf_path, output_dir / "mineru_raw")
            backend_used = "mineru"
        except Exception as exc:
            if backend == "mineru":
                raise
            fallback_reason = f"{type(exc).__name__}: {exc}"
            page_texts, backend_metadata = _extract_with_pypdf(pdf_path)
            backend_used = "pypdf"
    else:
        page_texts, backend_metadata = _extract_with_pypdf(pdf_path)

    pages = _pages_with_sections(page_texts)
    chunks = _chunk_pages(doc_id, pages, chunk_words, overlap_words)
    document_markdown = "\n\n".join(
        f"## PDF page {page['page_no']} | {page['section']}\n\n{page['text']}" for page in pages
    )
    write_jsonl(output_dir / "pages.jsonl", pages)
    write_jsonl(output_dir / "chunks.jsonl", chunks)
    (output_dir / "document.md").write_text(document_markdown + "\n", encoding="utf-8")
    manifest = {
        "schema_version": "1.0",
        "doc_id": doc_id,
        "source_pdf": str(pdf_path.resolve()),
        "source_url": source_url,
        "license_note": license_note,
        "pdf_sha256": sha256_file(pdf_path),
        "requested_backend": requested_backend,
        "backend_used": backend_used,
        "fallback_reason": fallback_reason,
        "backend_metadata": backend_metadata,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "page_count": len(pages),
        "nonempty_page_count": sum(bool(page["text"]) for page in pages),
        "character_count": sum(page["char_count"] for page in pages),
        "chunk_count": len(chunks),
        "chunk_words": chunk_words,
        "overlap_words": overlap_words,
        "outputs": {
            "pages": str((output_dir / "pages.jsonl").resolve()),
            "chunks": str((output_dir / "chunks.jsonl").resolve()),
            "markdown": str((output_dir / "document.md").resolve()),
        },
    }
    write_json(output_dir / "manifest.json", manifest)
    return manifest


def _short_pdf_excerpt(
    text: str,
    max_words: int = 30,
    evidence_terms: list[str] | tuple[str, ...] | None = None,
    comparison_terms: list[str] | tuple[str, ...] | None = None,
) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    cleaned = re.sub(r"</?(?:sup|sub)>", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(?<=\d)\s+\.\s+(?=\d)", ".", cleaned)
    period_token = "__PATHWEAVER_PERIOD__"
    protected = re.sub(
        r"\b(?:eqn?|figs?|refs?|no)\.",
        lambda match: match.group(0)[:-1] + period_token,
        cleaned,
        flags=re.IGNORECASE,
    )
    sentences = [sentence.replace(period_token, ".") for sentence in re.split(r"(?<=[.!?])\s+", protected)]
    action_terms = ("propose", "present", "generate", "compare", "reduce", "improve", "show", "use", "provide", "found")
    default_comparison_terms = (
        "linear interpolation",
        "is continuous",
        "discontinuous",
        "equal spacing",
        "computational effort",
        "convergence",
        "divergence",
    )
    candidate_spans = sentences + [
        f"{sentences[index]} {sentences[index + 1]}"
        for index in range(len(sentences) - 1)
        if not re.match(r"^\([a-z0-9]+\)\s", sentences[index + 1].lstrip(), flags=re.IGNORECASE)
    ]
    candidates = [sentence for sentence in candidate_spans if len(sentence.split()) >= 8]
    selected = max(
        candidates or sentences or [""],
        key=lambda sentence: (
            sum(term in sentence.lower() for term in (evidence_terms or DEFAULT_PDF_EVIDENCE_TERMS)) * 2
            + sum(term in sentence.lower() for term in action_terms) * 5
            + sum(term in sentence.lower() for term in (comparison_terms or default_comparison_terms)) * 4,
            min(len(sentence.split()), 40),
        ),
    )
    words = selected.split()
    normalized_words = [re.sub(r"[^a-z]", "", word.lower()) for word in words]
    action_stems = ("propos", "present", "generat", "compar", "reduc", "improv", "find", "show", "use", "provid", "construct")
    anchor = next(
        (index for index, word in enumerate(normalized_words) if any(word.startswith(stem) for stem in action_stems)),
        0,
    )
    start = max(0, anchor - 5)
    selected_words = words[start : start + max_words]
    prefix = "…" if start else ""
    suffix = "…" if start + max_words < len(words) else ""
    return prefix + " ".join(selected_words) + suffix


def _score_pdf_chunk(
    chunk: dict[str, Any],
    evidence_terms: list[str] | tuple[str, ...] | None = None,
    comparison_terms: list[str] | tuple[str, ...] | None = None,
) -> int:
    lowered = str(chunk.get("text") or "").lower()
    section = str(chunk.get("section") or "").lower()
    action_score = sum(
        term in lowered
        for term in ("we propose", "we present", "we compare", "reduces", "improves", "generating", "found by")
    )
    section_bonus = 4 if any(term in section for term in ("abstract", "introduction", "conclusion")) else 0
    page_bonus = 2 if int(chunk.get("page_start") or 0) == 1 else 0
    structured_evidence_bonus = 3 if re.search(r"(?:^|\n)(?:fig\.|figure|table)\s*\d", lowered) else 0
    comparison_score = sum(
        term in lowered
        for term in (comparison_terms or (
            "linear interpolation",
            "is continuous",
            "discontinuous",
            "equal spacing",
            "computational effort",
            "convergence",
            "divergence",
            "obtained from dft",
            "atomic forces",
        ))
    ) * 2
    return (
        sum(term in lowered for term in (evidence_terms or DEFAULT_PDF_EVIDENCE_TERMS)) * 3
        + action_score
        + section_bonus
        + page_bonus
        + structured_evidence_bonus
        + comparison_score
    )


def enrich_papers_from_parsed_cache(
    papers: list[PaperRecord],
    parsed_root: Path | None,
    max_chunks_per_paper: int = 3,
    evidence_terms: list[str] | tuple[str, ...] | None = None,
    comparison_terms: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    stats: dict[str, Any] = {"matched_papers": 0, "added_evidence": 0, "documents": []}
    if parsed_root is None or not parsed_root.exists():
        return stats
    for paper in papers:
        document_dir = parsed_root / paper.doc_id
        chunks_path = document_dir / "chunks.jsonl"
        manifest_path = document_dir / "manifest.json"
        if not chunks_path.exists() or not manifest_path.exists():
            continue
        chunks = read_jsonl(chunks_path)
        scored: list[tuple[int, int, dict[str, Any]]] = []
        for index, chunk in enumerate(chunks):
            score = _score_pdf_chunk(
                chunk, evidence_terms=evidence_terms, comparison_terms=comparison_terms
            )
            if score:
                scored.append((score, -index, chunk))
        ranked = [item[2] for item in sorted(scored, reverse=True)]
        selected: list[dict[str, Any]] = []
        seen_sections: set[str] = set()
        for chunk in ranked:
            section_key = str(chunk.get("section") or "unknown").casefold()
            if section_key in seen_sections:
                continue
            selected.append(chunk)
            seen_sections.add(section_key)
            if len(selected) >= max_chunks_per_paper:
                break
        if len(selected) < max_chunks_per_paper:
            selected_ids = {str(chunk.get("chunk_id")) for chunk in selected}
            selected.extend(
                chunk
                for chunk in ranked
                if str(chunk.get("chunk_id")) not in selected_ids
            )
            selected = selected[:max_chunks_per_paper]
        known_ids = {str(item.get("evidence_id") or "") for item in paper.evidence}
        added = 0
        for chunk in selected:
            evidence_id = f"pdf-{paper.doc_id}-{chunk['chunk_id'][:16]}"
            if evidence_id in known_ids:
                continue
            excerpt = _short_pdf_excerpt(
                str(chunk.get("text") or ""),
                evidence_terms=evidence_terms,
                comparison_terms=comparison_terms,
            )
            if not excerpt:
                continue
            paper.evidence.append(
                {
                    "evidence_id": evidence_id,
                    "locator": (
                        f"PDF p.{chunk['page_start']}; section={chunk.get('section') or 'unknown'}; "
                        f"chunk_id={chunk['chunk_id']}"
                    ),
                    "text": excerpt,
                    "source_content_hash": chunk["content_hash"],
                    "evidence_kind": "pdf_fulltext_span",
                }
            )
            added += 1
        paper.raw["parsed_pdf_cache"] = {
            "manifest": str(manifest_path),
            "selected_chunk_count": added,
        }
        stats["matched_papers"] += 1
        stats["added_evidence"] += added
        stats["documents"].append({"doc_id": paper.doc_id, "added_evidence": added})
    return stats
