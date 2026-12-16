"""Self-contained HTML view of an EvalForge result.

This is a reporting layer. It reads the JSON result from ``evalforge.run()`` and
never computes or changes a metric. The JSON stays the source of truth.
The page has inline CSS only: no scripts, no remote fonts, styles or images.
"""
from __future__ import annotations

import html
from typing import Any


def write_report(result: dict, path: Any) -> None:
    """Render the result and write it to ``path`` as UTF-8 HTML."""
    from pathlib import Path

    Path(path).write_text(render(result), encoding="utf-8")


def _check_result(result: Any) -> dict:
    if not isinstance(result, dict) or result.get("project") != "evalforge":
        raise ValueError("expected a result produced by reliable_ai_lab.evalforge.run()")
    for key in ("metrics", "limitations"):
        if key not in result:
            raise ValueError(f"EvalForge result is missing '{key}'")
    return result


def _esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def render(result: dict) -> str:
    """Return a complete HTML document for one EvalForge result."""
    result = _check_result(result)
    body = "".join([_header(result), _metrics(result), _paired(result), _groups(result),
                    _calibration(result), _risk_coverage(result), _limitations(result)])
    return (
        "<!doctype html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>EvalForge report</title>\n"
        f"<style>{_CSS}</style>\n"
        "</head>\n<body>\n<main>\n"
        f"{body}\n"
        "</main>\n</body>\n</html>\n"
    )


def _header(result: dict) -> str:
    return (
        "<header><h1>EvalForge report</h1>"
        f"<p class=\"meta\">Decision: <strong>{_esc(result.get('decision', 'unknown'))}</strong>. "
        "This page displays a saved JSON result. Synthetic or hand-authored data unless you know otherwise.</p>"
        "</header>"
    )


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return _esc(f"{value:.6g}")
    return _esc(value)


def _metrics(result: dict) -> str:
    rows = "".join(
        f"<tr><th>{_esc(name)}</th><td class=\"num\">{_fmt(value)}</td></tr>"
        for name, value in result["metrics"].items()
    )
    return f"<section><h2>Metrics</h2><table><tbody>{rows}</tbody></table></section>"


def _table(title: str, headers: list[str], rows: list[list[Any]]) -> str:
    head = "".join(f"<th class=\"num\">{_esc(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td class=\"num\">{_fmt(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return f"<section><h2>{_esc(title)}</h2><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></section>"


def _paired(result: dict) -> str:
    comparison = result.get("paired_comparison")
    if not comparison:
        return "<section><h2>Paired comparison</h2><p>No baseline answers were supplied.</p></section>"
    low, high = comparison["percentile_95_interval"]
    rows = [
        ["baseline exact match", comparison["baseline_exact_match"]],
        ["paired exact-match delta", comparison["paired_exact_match_delta"]],
        ["95% interval, low", low],
        ["95% interval, high", high],
        ["bootstrap draws", comparison["bootstrap_draws"]],
    ]
    return _table("Paired comparison", ["quantity", "value"], rows)


def _groups(result: dict) -> str:
    rows = [[g["group"], g["examples"], g["exact_match"]] for g in result.get("group_metrics", [])]
    return _table("Groups", ["group", "examples", "exact match"], rows)


def _calibration(result: dict) -> str:
    rows = [[b["lower"], b["upper"], b["count"], b["mean_confidence"], b["exact_match"]]
            for b in result.get("calibration_bins", [])]
    return _table("Calibration", ["lower", "upper", "count", "mean confidence", "exact match"], rows)


def _risk_coverage(result: dict) -> str:
    rows = [[r["threshold"], r["accepted"], r["coverage"], r["error_rate"]]
            for r in result.get("risk_coverage", [])]
    return _table("Risk and coverage", ["threshold", "accepted", "coverage", "error rate"], rows)


def _limitations(result: dict) -> str:
    items = "".join(f"<li>{_esc(item)}</li>" for item in result["limitations"])
    return f"<section><h2>Limitations</h2><ul>{items}</ul></section>"


_CSS = (
    "body{margin:0;font:16px/1.5 system-ui,sans-serif;color:#1b2430;background:#f6f7f9}"
    "main{max-width:880px;margin:0 auto;padding:24px}"
    "h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:28px 0 8px}"
    "table{width:100%;border-collapse:collapse;background:#fff}"
    "th,td{text-align:left;padding:6px 10px;border-bottom:1px solid #dde1e7}"
    "td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}"
    ".meta{color:#4a5565;margin:0}"
    "ul{padding-left:20px}"
)
