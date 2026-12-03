"""Claim-to-source checking. Lexical screening, NOT semantic truth verification."""
from __future__ import annotations
import re
from decimal import Decimal
from .common import documents, text, number, lexical_index, sentences, demo_sources

_QUANTITIES = re.compile(
    r"(?<!\w)(?P<number>-?\d+(?:\.\d+)?%?)(?:\s+(?P<unit>seconds?|minutes?|hours?)\b)?",
    re.I,
)
_TIME_SECONDS = {
    "second": Decimal("1"),
    "seconds": Decimal("1"),
    "minute": Decimal("60"),
    "minutes": Decimal("60"),
    "hour": Decimal("3600"),
    "hours": Decimal("3600"),
}
_NEGATION = re.compile(r"\b(no|not|never|without|cannot)\b", re.I)
# Capitalized name, then "uses", then a number. The verb is case-insensitive; the name is not.
_ASSOCIATION = re.compile(
    r"\b(?P<entity>(?:[A-Z][\w]*)(?:\s+[A-Z][\w]*)*)\s+(?i:uses)\s+"
    r"(?P<number>-?\d+(?:\.\d+)?%?)(?:\s+(?P<unit>seconds?|minutes?|hours?))?\b"
)


def _normalized_quantity(number_text: str, unit: str | None):
    if unit and not number_text.endswith("%"):
        return ("time", Decimal(number_text) * _TIME_SECONDS[unit.lower()])
    return ("number", number_text)


def _numeric_values(value: str) -> list[tuple[str, tuple[str, Decimal | str]]]:
    result = []
    for match in _QUANTITIES.finditer(value):
        number_text = match.group("number")
        unit = match.group("unit")
        result.append((number_text, _normalized_quantity(number_text, unit)))
    return result


def _associations(value: str) -> list[dict]:
    """Pairs from the narrow pattern `<Capitalized name> uses <quantity>`."""
    found = []
    for match in _ASSOCIATION.finditer(value):
        number_text = match.group("number")
        unit = match.group("unit")
        display = f"{number_text} {unit}" if unit else number_text
        found.append({"entity": match.group("entity"), "key": match.group("entity").casefold(),
                      "normalized": _normalized_quantity(number_text, unit), "display": display})
    return found


def _entity_values(value: str) -> dict[str, dict]:
    """One value per entity. An entity with two different quantities is left out."""
    grouped: dict[str, dict] = {}
    for item in _associations(value):
        bucket = grouped.setdefault(item["key"], {"entity": item["entity"], "values": {}})
        bucket["values"][item["normalized"]] = item["display"]
    clean = {}
    for key, bucket in grouped.items():
        if len(bucket["values"]) == 1:
            normalized, display = next(iter(bucket["values"].items()))
            clean[key] = {"entity": bucket["entity"], "normalized": normalized, "display": display}
    return clean


def association_swaps(claim: str, evidence: str) -> list[dict]:
    """Claim pairs whose quantity is present in the evidence, but on another entity."""
    claim_map = _entity_values(claim)
    evidence_map = _entity_values(evidence)
    evidence_values = {row["normalized"] for row in evidence_map.values()}
    swaps = []
    for key, claim_row in claim_map.items():
        evidence_row = evidence_map.get(key)
        if evidence_row is None or claim_row["normalized"] == evidence_row["normalized"]:
            continue
        if claim_row["normalized"] not in evidence_values:
            continue
        swaps.append({"entity": claim_row["entity"], "claim_value": claim_row["display"],
                      "evidence_value": evidence_row["display"]})
    return swaps


def check_claim(claim: str, sources: list[dict], source_ids: list[str],
                threshold: float = 0.35) -> dict:
    claim = text(claim, "claim", 5000)
    threshold = number(threshold, "threshold", 0.0, 1.0)
    known = {row["id"]: row for row in sources}
    if not isinstance(source_ids, list) or any(not isinstance(x, str) for x in source_ids):
        raise ValueError("source_ids must be a list of strings")
    missing = sorted(set(source_ids) - set(known))
    if missing:
        return {"claim": claim, "status": "invalid_citation", "missing_sources": missing,
                "similarity": 0.0, "evidence": None, "association_swaps": []}
    if not source_ids:
        return {"claim": claim, "status": "uncited", "similarity": 0.0, "evidence": None, "association_swaps": []}
    candidates = [(ident, sentence) for ident in dict.fromkeys(source_ids)
                  for sentence in sentences(known[ident]["text"])]
    scores, _ = lexical_index([s for _, s in candidates], claim)
    best = int(scores.argmax())
    ident, evidence = candidates[best]
    score = float(scores[best])
    evidence_numbers = {normalized for _, normalized in _numeric_values(evidence)}
    absent_numbers = sorted({number_text for number_text, normalized in _numeric_values(claim)
                             if normalized not in evidence_numbers})
    negation_mismatch = bool(_NEGATION.search(claim)) != bool(_NEGATION.search(evidence))
    swaps = association_swaps(claim, evidence)
    if score <= 0 or score < threshold:
        status = "insufficient_evidence"
    elif absent_numbers:
        status = "numeric_review"
    elif swaps:
        status = "association_review"
    elif negation_mismatch:
        status = "negation_review"
    else:
        status = "lexically_supported"
    return {"claim": claim, "status": status, "similarity": round(score, 6),
            "evidence": {"source_id": ident, "quote": evidence},
            "unmatched_numbers": absent_numbers, "negation_mismatch": negation_mismatch,
            "association_swaps": swaps}


def run(payload: dict) -> dict:
    sources = documents(payload.get("sources"))
    claims = payload.get("claims")
    if not isinstance(claims, list) or not 1 <= len(claims) <= 100:
        raise ValueError("claims must contain 1..100 objects")
    threshold = number(payload.get("threshold", 0.35), "threshold", 0, 1)
    results = []
    for row in claims:
        if not isinstance(row, dict):
            raise ValueError("each claim must be an object")
        results.append(check_claim(row.get("text"), sources, row.get("source_ids", []), threshold))
    supported = sum(r["status"] == "lexically_supported" for r in results)
    return {"project": "evidence-gate", "decision": "review_required" if supported < len(results) else "lexical_checks_passed",
            "metrics": {"claims": len(results), "lexically_supported": supported,
                        "needs_review": len(results) - supported},
            "claims": results,
            "limitations": ["Similarity is not a probability of truth.",
                            "Numeric comparison normalizes only full singular/plural spellings of seconds, minutes and hours; abbreviations, bare values and other units are not converted.",
                            "Numbers and negations are heuristic checks; paraphrases, unsupported or ambiguous units, entities and multi-hop claims can be misclassified.",
                            "association_review only compares a capitalized name, the word uses, and a quantity in the same sentence. A paraphrase or a value stated in another sentence is not treated as a swap, and the flag is not proof the claim is false.",
                            "A passing lexical check must not authorize a consequential action."]}


def sample(seed: int = 7) -> dict:
    return {"_provenance": "Synthetic teaching fixture, not a real incident.",
            "sources": demo_sources(), "claims": [
                {"text": "The inference queue limit is 128 requests.", "source_ids": ["queue"]},
                {"text": "The cache time to live is 600 seconds.", "source_ids": ["cache"]},
                {"text": "Scaling requires human approval.", "source_ids": ["missing-runbook"]},
                {"text": "Scaling does not require human approval.", "source_ids": ["queue"]},
                {"text": "The outage was caused by a satellite.", "source_ids": ["network"]},
            ]}
