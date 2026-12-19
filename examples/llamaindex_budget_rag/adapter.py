"""Map saved LlamaIndex-shaped retrieval results onto a Budget RAG payload.

LlamaIndex is not imported. A saved case is JSON, or an object with the same
fields, that a caller already has. The adapter only renames fields and hands the
result to reliable_ai_lab.budget_rag.run.
"""
from __future__ import annotations

from typing import Any

MAX_NODES = 500


def _nonempty(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be nonempty text")
    return value


def _node(node: Any, index: int, seen: set[str]) -> dict:
    if not isinstance(node, dict):
        raise ValueError(f"node {index + 1} must be an object")
    node_id = _nonempty(node.get("node_id"), f"node {index + 1} node_id")
    if node_id in seen:
        raise ValueError(f"node_id {node_id!r} appears more than once")
    seen.add(node_id)
    # Budget RAG splits each document into sentences, so one node becomes one document.
    return {"id": node_id, "text": _nonempty(node.get("text"), f"node {node_id} text")}


def to_budget_payload(case: dict, *, word_budget: int = 60) -> dict:
    """Build the dict Budget RAG already accepts. LlamaIndex scores are not used."""
    if not isinstance(case, dict):
        raise ValueError("each saved case must be an object")
    query = _nonempty(case.get("query"), "query")
    nodes = case.get("nodes")
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= MAX_NODES:
        raise ValueError(f"nodes must contain 1..{MAX_NODES} records")
    seen: set[str] = set()
    documents = [_node(node, index, seen) for index, node in enumerate(nodes)]
    payload: dict[str, Any] = {"query": query, "documents": documents, "word_budget": word_budget}
    expected = case.get("expected_source_ids")
    if expected is not None:
        payload["expected_source_ids"] = expected
    return payload


def evaluate(case: dict, *, word_budget: int = 60) -> dict:
    """Run the saved case through Budget RAG. No second metric is computed here."""
    from reliable_ai_lab.budget_rag import run

    return run(to_budget_payload(case, word_budget=word_budget))


def main(argv: list[str] | None = None) -> int:
    import json
    import sys
    from pathlib import Path

    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        raise SystemExit("usage: python examples/llamaindex_budget_rag/adapter.py saved_retrievals.json")
    document = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    cases = document.get("cases") if isinstance(document, dict) else None
    if not isinstance(cases, list) or not cases:
        raise SystemExit("saved file must contain a nonempty 'cases' list")
    report = {case.get("name", f"case-{index + 1}"): evaluate(case) for index, case in enumerate(cases)}
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
