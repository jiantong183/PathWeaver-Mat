from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

from .io_utils import load_env_file, read_json, read_jsonl
from .models import PaperRecord
from .pdf_parser import parse_pdf
from .pipeline import run_pipeline
from .profiles import corpus_path_for_profile, load_profile
from .retrieval import OfflineRetriever, SciverseClient


DEMO_ROOT = Path(__file__).resolve().parents[1]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="PathWeaver-Mat literature Agent demo")
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="Run retrieval-to-report pipeline")
    run_parser.add_argument("--mode", choices=["offline", "sciverse", "hybrid"], default="offline")
    run_parser.add_argument("--config", type=Path, default=DEMO_ROOT / "config" / "demo.json")
    run_parser.add_argument(
        "--profile",
        type=Path,
        default=None,
        help="Domain profile JSON; defaults to config.default_profile",
    )
    run_parser.add_argument("--question", default=None)
    run_parser.add_argument("--output", type=Path, default=DEMO_ROOT / "runs" / "offline-demo")
    run_parser.add_argument("--env-file", type=Path, default=DEMO_ROOT / ".env")
    run_parser.add_argument(
        "--replay-search-results",
        type=Path,
        default=None,
        help="Replay a saved search_results.jsonl without calling Sciverse again",
    )
    run_parser.add_argument(
        "--parsed-root",
        type=Path,
        default=DEMO_ROOT / "data" / "parsed",
        help="Directory containing per-document PDF parse caches",
    )

    parse_parser = subparsers.add_parser("parse-pdf", help="Parse a PDF into page/chunk caches")
    parse_parser.add_argument("--input", type=Path, required=True)
    parse_parser.add_argument("--doc-id", required=True)
    parse_parser.add_argument("--output-root", type=Path, default=DEMO_ROOT / "data" / "parsed")
    parse_parser.add_argument("--backend", choices=["auto", "mineru", "pypdf"], default="auto")
    parse_parser.add_argument("--source-url", default="")
    parse_parser.add_argument("--license-note", default="")

    smoke_parser = subparsers.add_parser("sciverse-smoke", help="Test Sciverse authentication and search")
    smoke_parser.add_argument("--env-file", type=Path, default=DEMO_ROOT / ".env")
    smoke_parser.add_argument("--profile", type=Path, default=None)
    smoke_parser.add_argument("--query", default=None)
    smoke_parser.add_argument("--top-k", type=int, default=3)
    return parser


def command_run(args: argparse.Namespace) -> int:
    config = read_json(args.config)
    profile, profile_path = load_profile(args.profile or config.get("default_profile"))
    question = args.question or profile["default_question"]
    corpus_path: Path | None = None
    if args.replay_search_results:
        papers = [PaperRecord(**item) for item in read_jsonl(args.replay_search_results)]
        for paper in papers:
            paper.title = re.sub(r"<[^>]+>", "", html.unescape(paper.title))
        if args.mode in {"offline", "hybrid"}:
            corpus_path = corpus_path_for_profile(profile)
    elif args.mode in {"offline", "hybrid"}:
        corpus_path = corpus_path_for_profile(profile)
        retriever = OfflineRetriever(corpus_path, profile.get("query_expansion") or {})
        papers = retriever.search(question, top_k=int(config["top_k"]))
    if not args.replay_search_results and args.mode in {"sciverse", "hybrid"}:
        load_env_file(args.env_file)
        client = SciverseClient(timeout=int(config.get("sciverse_timeout_seconds", 30)))
        online_papers = client.search_as_papers(
            question,
            top_k=min(int(config.get("sciverse_top_k", 10)), 20),
            evidence_terms=profile["evidence_terms"],
        )
        papers = [*papers, *online_papers] if args.mode == "hybrid" else online_papers
    manifest = run_pipeline(
        question=question,
        mode=args.mode,
        output_dir=args.output,
        papers=papers,
        screening_threshold=float(config["screening_threshold"]),
        evidence_gate=float(config["evidence_gate"]),
        config_path=args.config,
        corpus_path=corpus_path,
        parsed_root=args.parsed_root,
        profile=profile,
        profile_path=profile_path,
        random_seed=int(config.get("random_seed", 20260811)),
        pdf_max_chunks_per_paper=int(config.get("pdf_max_chunks_per_paper", 3)),
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(f"\nReport: {args.output / 'report.md'}")
    return 0


def command_parse_pdf(args: argparse.Namespace) -> int:
    manifest = parse_pdf(
        pdf_path=args.input,
        doc_id=args.doc_id,
        output_root=args.output_root,
        backend=args.backend,
        source_url=args.source_url,
        license_note=args.license_note,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


def command_smoke(args: argparse.Namespace) -> int:
    profile, _ = load_profile(args.profile)
    load_env_file(args.env_file)
    client = SciverseClient()
    query = args.query or profile["default_question"]
    data = client.agentic_search(query, top_k=args.top_k)
    hits = data.get("hits") or []
    print(f"Sciverse connection OK. hits={len(hits)}")
    for index, hit in enumerate(hits, 1):
        title = hit.get("title") or hit.get("name") or "untitled"
        doc_id = hit.get("doc_id") or hit.get("id") or "unknown"
        score = hit.get("score") or hit.get("similarity") or 0
        print(f"{index}. score={score} doc_id={doc_id} title={title}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return command_run(args)
        if args.command == "sciverse-smoke":
            return command_smoke(args)
        if args.command == "parse-pdf":
            return command_parse_pdf(args)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 2
