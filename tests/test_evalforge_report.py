import copy
import re

import pytest

from reliable_ai_lab import evalforge as evalforge_model
from reliable_ai_lab import evalforge_report as report


@pytest.fixture(scope="module")
def result():
    return evalforge_model.run(evalforge_model.sample())


def test_write_report_round_trip(result, tmp_path):
    target = tmp_path / "report.html"
    report.write_report(result, target)
    assert target.read_text(encoding="utf-8") == report.render(result)


def test_render_is_deterministic(result):
    assert report.render(result) == report.render(result)


def test_page_is_self_contained(result):
    html = report.render(result)
    assert "<script" not in html.lower()
    assert "<link" not in html.lower()
    assert "@import" not in html
    assert not re.search(r"https?://", html)
    assert "src=" not in html.lower()


def test_metrics_are_copied_from_the_json_result(result):
    html = report.render(result)
    for name, value in result["metrics"].items():
        assert f"<th>{name}</th>" in html
        shown = f"{value:.6g}" if isinstance(value, float) else str(value)
        assert f">{shown}</td>" in html


def test_paired_and_group_sections_present(result):
    html = report.render(result)
    assert "Paired comparison" in html
    assert "runbook" in html and "operations" in html


def test_missing_baseline_is_explained(result):
    no_baseline = evalforge_model.sample()
    for row in no_baseline["records"]:
        row.pop("baseline_answer")
    html = report.render(evalforge_model.run(no_baseline))
    assert "No baseline answers were supplied." in html


def test_user_text_is_escaped(result):
    hostile = copy.deepcopy(result)
    hostile["group_metrics"][0]["group"] = "<script>alert(1)</script>"
    hostile["limitations"][0] = "<img src=x onerror=alert(1)>"
    html = report.render(hostile)
    assert "<script>alert(1)" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<img src=x" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_rejects_results_from_other_projects(result):
    with pytest.raises(ValueError):
        report.render({**result, "project": "inference-twin"})


def test_rejects_results_missing_required_sections(result):
    incomplete = {k: v for k, v in result.items() if k != "limitations"}
    with pytest.raises(ValueError):
        report.render(incomplete)
