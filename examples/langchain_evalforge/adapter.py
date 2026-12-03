"""Map saved LangChain-shaped runs onto an EvalForge payload.

LangChain is not imported. A saved run is JSON, or a small object with the
same fields, that a caller already has. This file does not call a chain.
"""
from __future__ import annotations

from typing import Any


_AI_ROLES = {"ai", "assistant"}
_PASSTHROUGH = ("baseline_answer", "latency_ms", "cost_usd", "group")


def _nonempty(value: Any) -> str | None:
    if isinstance(value, str) and value.strip():
        return value
    return None


def _content(value: Any) -> str | None:
    text = _nonempty(value)
    if text is not None:
        return text
    if isinstance(value, dict):
        return _nonempty(value.get("content"))
    content = getattr(value, "content", None)
    if isinstance(content, str) and content.strip():
        return content
    return None


def _field(message: Any, name: str) -> Any:
    if isinstance(message, dict):
        return message.get(name)
    return getattr(message, name, None)


def _separate_output(run: dict) -> bool:
    if _content(run.get("output")) is not None or _nonempty(run.get("result")) is not None:
        return True
    outputs = run.get("outputs")
    if isinstance(outputs, dict) and _content(outputs.get("output")) is not None:
        return True
    return isinstance(run.get("messages"), list)


def _model_output(run: dict) -> str | None:
    found = _content(run.get("output"))
    if found is not None:
        return found
    outputs = run.get("outputs")
    if isinstance(outputs, dict):
        found = _content(outputs.get("output"))
        if found is not None:
            return found
    found = _nonempty(run.get("result"))
    if found is not None:
        return found
    messages = run.get("messages")
    if isinstance(messages, list):
        for message in reversed(messages):
            role = _field(message, "type") or _field(message, "role")
            if role in _AI_ROLES:
                found = _content(_field(message, "content"))
                if found is None:
                    found = _content(message)
                if found is not None:
                    return found
    return None


def _reference(run: dict) -> str | None:
    found = _nonempty(run.get("reference")) or _nonempty(run.get("reference_answer"))
    if found is not None:
        return found
    # LangChain QA stores the ground truth on "answer" and the model text on "result".
    if _separate_output(run):
        return _nonempty(run.get("answer"))
    return None


def _record(run: Any, index: int) -> dict:
    if not isinstance(run, dict):
        raise ValueError("each saved run must be an object")
    output = _model_output(run)
    reference = _reference(run)
    if output is None and not _separate_output(run):
        output = _nonempty(run.get("answer"))
        reference = _nonempty(run.get("reference"))
    if output is None:
        raise ValueError("saved run has no model output")
    if reference is None:
        raise ValueError("saved run has no reference answer")
    if "confidence" not in run:
        raise ValueError("saved run has no confidence; supply the score you already have")
    ident = run.get("id", f"run-{index + 1}")
    if not isinstance(ident, str) or not ident.strip():
        raise ValueError("saved run id must be nonempty text")
    record = {"id": ident, "reference": reference, "answer": output, "confidence": run["confidence"]}
    for key in _PASSTHROUGH:
        if key in run:
            record[key] = run[key]
    return record


def to_evalforge_payload(runs: list, *, seed: int = 7, bootstrap_draws: int = 1000) -> dict:
    """Build the dict EvalForge already accepts. Questions are not copied in."""
    if not isinstance(runs, list) or not runs:
        raise ValueError("runs must contain at least one saved run")
    return {
        "seed": seed,
        "bootstrap_draws": bootstrap_draws,
        "records": [_record(run, index) for index, run in enumerate(runs)],
    }


def evaluate(runs: list, *, seed: int = 7, bootstrap_draws: int = 1000) -> dict:
    """Score saved runs with EvalForge. No second metric is computed here."""
    from reliable_ai_lab.evalforge import run

    return run(to_evalforge_payload(runs, seed=seed, bootstrap_draws=bootstrap_draws))


def main(argv: list[str] | None = None) -> int:
    import json
    import sys
    from pathlib import Path

    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 1:
        raise SystemExit("usage: python examples/langchain_evalforge/adapter.py saved_runs.json")
    runs = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    json.dump(evaluate(runs), sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
