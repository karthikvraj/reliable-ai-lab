import copy
import json
from pathlib import Path

import pytest

from reliable_ai_lab.__main__ import main
from reliable_ai_lab.benchmark import run_benchmarks
from reliable_ai_lab.scenario_packs import run_scenario_pack, validate_pack

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "benchmark_packs" / "grounding-mixed.json"


def base_pack():
    return {
        "schema_version": "1.0",
        "pack_id": "unit-pack",
        "provenance": "Synthetic unit-test pack.",
        "sources": [{"id": "s1", "text": "The queue limit is 128 requests."}],
        "cases": [
            {"id": "ok", "track": "grounding", "claim": "The queue limit is 128 requests.",
             "source_ids": ["s1"], "expected_status": "lexically_supported"},
        ],
    }


def example():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


def test_valid_pack_all_cases_pass():
    result = run_scenario_pack(base_pack())
    assert result["summary"] == {"passed": 1, "total": 1, "all_passed": True}
    assert result["external_pack"] is True and result["comparable_to_bundled"] is False


def test_mixed_pack_reports_the_failing_row():
    result = run_scenario_pack(example())
    assert result["summary"] == {"passed": 5, "total": 6, "all_passed": False}
    failing = [row["id"] for row in result["tracks"]["grounding"]["cases"] if not row["passed"]]
    assert failing == ["demo-fail-1"]


def test_result_shape_matches_bundled_benchmark_tracks():
    bundled = run_benchmarks()
    external = run_scenario_pack(example())
    assert set(external["tracks"]["grounding"]) == set(bundled["tracks"]["grounding"])
    assert set(external["tracks"]["grounding"]["cases"][0]) >= {"id", "expected_status", "observed_status", "passed"}


def test_bundled_benchmark_is_unchanged():
    result = run_benchmarks()
    assert result["summary"] == {"passed": 7, "total": 7, "all_passed": True}
    assert "external_pack" not in result


def test_pack_hash_is_deterministic_and_changes_with_content():
    pack = base_pack()
    first = run_scenario_pack(pack)["pack_sha256"]
    assert first == run_scenario_pack(copy.deepcopy(pack))["pack_sha256"]
    pack["cases"][0]["claim"] = "The queue limit is 256 requests."
    assert run_scenario_pack(pack)["pack_sha256"] != first


def test_external_results_disclose_non_comparability():
    text = " ".join(run_scenario_pack(base_pack())["limitations"])
    assert "not comparable to the bundled benchmark" in text
    assert "not estimates of production accuracy" in text


@pytest.mark.parametrize("mutate", [
    lambda p: p.update(extra=True),
    lambda p: p.update(schema_version="2.0"),
    lambda p: p.update(pack_id="Bad_ID"),
    lambda p: p.pop("provenance"),
    lambda p: p.pop("sources"),
    lambda p: p.update(cases=[]),
    lambda p: p["cases"].append(copy.deepcopy(p["cases"][0])),
    lambda p: p["cases"][0].update(track="retrieval"),
    lambda p: p["cases"][0].update(expected_status="looks_fine"),
    lambda p: p["cases"][0].update(source_ids=["nowhere"]),
    lambda p: p["cases"][0].update(surprise=1),
    lambda p: p.update(sources=[{"id": "s1"}]),
])
def test_invalid_packs_are_rejected(mutate):
    pack = base_pack()
    mutate(pack)
    with pytest.raises(ValueError):
        validate_pack(pack)


def test_non_object_pack_is_rejected():
    with pytest.raises(ValueError):
        validate_pack(["not", "a", "pack"])


def test_cli_runs_a_pack_and_reports_invalid_ones(tmp_path, capsys):
    assert main(["benchmark", "--pack", str(EXAMPLE)]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["summary"]["total"] == 6

    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"schema_version": "1.0"}), encoding="utf-8")
    assert main(["benchmark", "--pack", str(bad)]) == 2
    assert "Error:" in capsys.readouterr().err
