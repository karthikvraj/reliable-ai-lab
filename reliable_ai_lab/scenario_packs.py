"""External benchmark scenario packs (JSON), validated against schema 1.0.

A pack is caller-supplied synthetic data. Its results are never presented as
the bundled benchmark or as comparable to it. Only the grounding track is
supported so far.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from .common import documents, text

SCHEMA_VERSION = "1.0"
SUPPORTED_TRACKS = ("grounding",)
# Every status that evidence_gate.check_claim() can return.
GROUNDING_STATUSES = (
    "association_review",
    "insufficient_evidence",
    "invalid_citation",
    "lexically_supported",
    "negation_review",
    "numeric_review",
    "uncited",
)
TOP_LEVEL_KEYS = {"schema_version", "pack_id", "provenance", "sources", "cases"}
CASE_KEYS = {"id", "track", "claim", "source_ids", "expected_status"}
MAX_CASES = 200
_PACK_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")


def _reject_unknown(record: dict, allowed: set[str], where: str) -> None:
    unknown = set(record) - allowed
    if unknown:
        raise ValueError(f"{where}: unknown field(s): {', '.join(sorted(unknown))}")


def validate_pack(pack: Any) -> dict:
    """Return the pack if it matches schema 1.0; otherwise raise ValueError with the reason."""
    if not isinstance(pack, dict):
        raise ValueError("scenario pack must be a JSON object")
    _reject_unknown(pack, TOP_LEVEL_KEYS, "pack")
    if pack.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"schema_version must be {SCHEMA_VERSION!r}")
    pack_id = pack.get("pack_id")
    if not isinstance(pack_id, str) or not _PACK_ID.match(pack_id):
        raise ValueError("pack_id must be 2-64 lowercase letters, digits or hyphens")
    text(pack.get("provenance"), "provenance", 500)
    documents(pack.get("sources"))
    cases = pack.get("cases")
    if not isinstance(cases, list) or not 1 <= len(cases) <= MAX_CASES:
        raise ValueError(f"cases must contain 1..{MAX_CASES} records")
    seen: set[str] = set()
    source_ids = {source["id"] for source in pack["sources"]}
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(f"case {index + 1} must be an object")
        where = f"case {case.get('id', index + 1)!r}"
        _reject_unknown(case, CASE_KEYS, where)
        case_id = text(case.get("id"), f"{where} id", 100)
        if case_id in seen:
            raise ValueError(f"case id {case_id!r} appears more than once")
        seen.add(case_id)
        if case.get("track") not in SUPPORTED_TRACKS:
            raise ValueError(f"{where}: track must be one of {', '.join(SUPPORTED_TRACKS)}")
        text(case.get("claim"), f"{where} claim", 5000)
        ids = case.get("source_ids")
        if not isinstance(ids, list) or any(not isinstance(x, str) for x in ids):
            raise ValueError(f"{where}: source_ids must be a list of strings")
        if case.get("expected_status") not in GROUNDING_STATUSES:
            raise ValueError(f"{where}: expected_status must be one of {', '.join(GROUNDING_STATUSES)}")
        missing = sorted(set(ids) - source_ids)
        if missing and case["expected_status"] != "invalid_citation":
            raise ValueError(f"{where}: cites unknown source(s) {', '.join(missing)}")
    return pack


_LIMITATIONS = [
    "External pack results describe the supplied synthetic cases only; they are not estimates of production accuracy.",
    "Results are not comparable to the bundled benchmark unless the pack, sources and configuration are controlled and shared.",
    "Grounding checks are lexical heuristics from evidence_gate, not semantic truth verification.",
]


def run_scenario_pack(pack: dict) -> dict:
    """Run a validated pack and return the same tracks/summary shape as the bundled benchmark."""
    from . import evidence_gate

    validate_pack(pack)
    sources = documents(pack["sources"])
    rows_by_track: dict[str, list[dict]] = {}
    for case in pack["cases"]:
        result = evidence_gate.check_claim(case["claim"], sources, case["source_ids"])
        rows_by_track.setdefault(case["track"], []).append({
            "id": case["id"],
            "expected_status": case["expected_status"],
            "observed_status": result["status"],
            "similarity": result["similarity"],
            "passed": result["status"] == case["expected_status"],
        })
    tracks = {}
    for track, rows in sorted(rows_by_track.items()):
        tracks[track] = {"cases": rows,
                         "summary": {"passed": sum(r["passed"] for r in rows), "total": len(rows)}}
    all_rows = [row for rows in rows_by_track.values() for row in rows]
    passed = sum(r["passed"] for r in all_rows)
    canonical = json.dumps(pack, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": "external_scenario_pack",
        "pack_id": pack["pack_id"],
        "pack_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "provenance": pack["provenance"],
        "external_pack": True,
        "comparable_to_bundled": False,
        "tracks": tracks,
        "summary": {"passed": passed, "total": len(all_rows), "all_passed": passed == len(all_rows)},
        "limitations": list(_LIMITATIONS),
    }
