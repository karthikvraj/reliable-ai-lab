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


def _model_output(run: dict) -> str | None:
    # Select by field presence. An unusable prediction must never fall through
    # to a reference answer or an earlier assistant turn.
    if "output" in run:
        return _content(run["output"])
    if "outputs" in run:
        outputs = run["outputs"]
        return _content(outputs.get("output")) if isinstance(outputs, dict) else None
    if "result" in run:
        return _nonempty(run["result"])
    if "messages" in run:
        messages = run["messages"]
        if isinstance(messages, list):
            for message in reversed(messages):
                role = _field(message, "type") or _field(message, "role")
                if role in ("human", "user"):
                    break
                if isinstance(role, str) and role in _AI_ROLES:
                    return _nonempty(_field(message, "content"))
        return None
    return _nonempty(run.get("answer"))


def _record(run: Any, index: int) -> dict:
    if not isinstance(run, dict):
        raise ValueError("each saved run must be an object")
    output = _model_output(run)
    reference = _nonempty(run.get("reference")) or _nonempty(run.get("reference_answer"))
    if reference is None and "result" in run:
        # The QA format uses "answer" for the ground truth.
        reference = _nonempty(run.get("answer"))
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
