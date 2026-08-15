from __future__ import annotations

from pathlib import Path
from typing import Any

from .io_utils import read_json


DEMO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILE_PATH = DEMO_ROOT / "config" / "profiles" / "solid_electrolyte_ion_migration.json"

REQUIRED_PROFILE_KEYS = {
    "schema_version",
    "profile_id",
    "display_name",
    "report_title",
    "default_question",
    "offline_corpus",
    "screening_terms",
    "query_expansion",
    "evidence_terms",
    "material_aliases",
    "subject_rules",
    "unit_aliases",
    "fact_rules",
    "gap",
}

REQUIRED_GAP_KEYS = {
    "gap_id",
    "required_doc_ids",
    "status_when_passed",
    "problem",
    "missing_or_conflicting_evidence",
    "novelty_basis",
    "operability",
    "falsifiable_hypothesis",
    "suggested_validation",
}


def resolve_profile_path(value: str | Path | None) -> Path:
    if value is None:
        return DEFAULT_PROFILE_PATH
    path = Path(value)
    if path.is_absolute():
        return path
    candidate = DEMO_ROOT / path
    return candidate if candidate.exists() else path


def load_profile(path: str | Path | None = None) -> tuple[dict[str, Any], Path]:
    resolved = resolve_profile_path(path).resolve()
    if not resolved.exists():
        raise FileNotFoundError(f"Domain profile not found: {resolved}")
    profile = read_json(resolved)
    missing = sorted(REQUIRED_PROFILE_KEYS - set(profile))
    if missing:
        raise ValueError(f"Domain profile is missing required keys: {', '.join(missing)}")
    gap = profile.get("gap")
    if not isinstance(gap, dict):
        raise ValueError("Domain profile gap must be an object")
    missing_gap = sorted(REQUIRED_GAP_KEYS - set(gap))
    if missing_gap:
        raise ValueError(f"Domain profile gap is missing required keys: {', '.join(missing_gap)}")
    for list_key in ("screening_terms", "evidence_terms", "subject_rules", "fact_rules"):
        if not isinstance(profile.get(list_key), list):
            raise ValueError(f"Domain profile {list_key} must be a list")
    return profile, resolved


def corpus_path_for_profile(profile: dict[str, Any]) -> Path:
    path = Path(str(profile["offline_corpus"]))
    return path if path.is_absolute() else DEMO_ROOT / path
