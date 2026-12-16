"""External benchmark scenario packs (JSON), validated against schema 1.0.

A pack is caller-supplied synthetic data. Its results are never presented as
the bundled benchmark or as comparable to it. Only the grounding track is
supported so far.
"""
from __future__ import annotations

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
