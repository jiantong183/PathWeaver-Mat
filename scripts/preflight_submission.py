from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


REQUIRED_FILES = (
    "README.md",
    "run_demo.py",
    "config/demo.json",
    "config/profiles/solid_electrolyte_ion_migration.json",
    "config/profiles/high_entropy_alloy_mechanical_properties.json",
    "data/seed_corpus.jsonl",
    "data/hea_seed_corpus.jsonl",
    "pathweaver_demo/cli.py",
    "pathweaver_demo/pipeline.py",
    "pathweaver_demo/pdf_parser.py",
    "gold_standard/evaluate_gold_set.py",
    "tests/test_pipeline.py",
)

FORBIDDEN_PARTS = {
    ".env",
    ".git",
    ".next",
    ".venv-mineru",
    ".vinext",
    ".wrangler",
    "__pycache__",
    "dist",
    "mineru_raw",
    "node_modules",
}

TEXT_SUFFIXES = {
    ".csv",
    ".json",
    ".jsonl",
    ".md",
    ".mjs",
    ".ps1",
    ".py",
    ".ts",
    ".tsx",
    ".txt",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_hashes(root: Path) -> list[str]:
    hash_file = root / "SHA256SUMS.txt"
    if not hash_file.exists():
        return []
    errors: list[str] = []
    for line in hash_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, relative = line.split("  ", 1)
        target = root / Path(relative)
        if not target.is_file():
            errors.append(f"hash target missing: {relative}")
        elif sha256_file(target) != expected:
            errors.append(f"hash mismatch: {relative}")
    return errors


def scan(root: Path, strict_package: bool = False) -> dict[str, object]:
    errors: list[str] = []
    warnings: list[str] = []
    for relative in REQUIRED_FILES:
        if not (root / relative).is_file():
            errors.append(f"required file missing: {relative}")

    config_path = root / "config" / "demo.json"
    if config_path.exists():
        config = json.loads(config_path.read_text(encoding="utf-8"))
        expected_keys = {
            "random_seed",
            "top_k",
            "sciverse_top_k",
            "sciverse_timeout_seconds",
            "screening_threshold",
            "evidence_gate",
            "pdf_max_chunks_per_paper",
        }
        missing = sorted(expected_keys - set(config))
        if missing:
            errors.append(f"key parameters missing from config: {', '.join(missing)}")
        if not isinstance(config.get("random_seed"), int):
            errors.append("random_seed must be an integer")

    scan_paths = sorted(root.rglob("*")) if strict_package else [root / ".env.example"]
    for path in scan_paths:
        relative = path.relative_to(root).as_posix()
        if any(part in FORBIDDEN_PARTS for part in path.relative_to(root).parts):
            if strict_package:
                errors.append(f"forbidden path present: {relative}")
            continue
        if strict_package and path.is_file() and path.suffix.lower() in {".pdf", ".pyc"}:
            errors.append(f"forbidden file type present: {relative}")
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r"(?im)^\s*SCIVERSE_API_TOKEN\s*=\s*(.+?)\s*$", text):
            value = match.group(1).strip().strip("\"'")
            if value and value != "replace_with_your_token":
                errors.append(f"non-placeholder Sciverse token assignment: {relative}")
        if re.search(r"(?i)authorization\s*:\s*bearer\s+[A-Za-z0-9._-]{12,}", text):
            errors.append(f"possible bearer credential: {relative}")
        if re.search(r"(?<![A-Za-z0-9])(?:C|D):[\\/]", text):
            errors.append(f"absolute local path present: {relative}")

    if strict_package:
        errors.extend(verify_hashes(root))
    if sys.version_info < (3, 10):
        errors.append(f"Python 3.10+ required; found {sys.version.split()[0]}")
    if not (root / ".env").exists():
        warnings.append("No local .env found; offline mode is available, online Sciverse mode is disabled.")
    return {
        "root": str(root),
        "python": sys.version.split()[0],
        "strict_package": strict_package,
        "status": "ok" if not errors else "failed",
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="PathWeaver-Mat submission preflight")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--strict-package", action="store_true")
    args = parser.parse_args()
    result = scan(args.root.resolve(), strict_package=args.strict_package)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
