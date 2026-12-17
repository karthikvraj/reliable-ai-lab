import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ADAPTER_PATH = ROOT / "examples" / "llamaindex_budget_rag" / "adapter.py"
SAVED = ROOT / "examples" / "llamaindex_budget_rag" / "saved_retrievals.json"


def load():
    spec = importlib.util.spec_from_file_location("llamaindex_budget_rag_adapter", ADAPTER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cases():
    return json.loads(SAVED.read_text(encoding="utf-8"))["cases"]


def test_adapter_is_outside_the_core_package_and_does_not_import_llama_index():
    assert ADAPTER_PATH.is_file()
    assert "reliable_ai_lab" not in ADAPTER_PATH.parts
    assert "llama_index" not in ADAPTER_PATH.read_text(encoding="utf-8")
    load()
    assert not any(name.startswith("llama_index") for name in sys.modules)


def test_each_node_becomes_one_document_keyed_by_node_id():
    payload = load().to_budget_payload(cases()[0], word_budget=60)
    assert [d["id"] for d in payload["documents"]] == ["n1", "n2", "n3"]
    assert payload["documents"][0]["text"].startswith("GPU memory pressure")
    assert payload["word_budget"] == 60
    assert payload["expected_source_ids"] == ["n1", "n2"]


def test_llama_index_scores_and_metadata_are_not_passed_to_budget_rag():
    payload = load().to_budget_payload(cases()[0])
    assert all(set(d) == {"id", "text"} for d in payload["documents"])


def test_missing_expected_ids_are_omitted_not_invented():
    payload = load().to_budget_payload(cases()[1])
    assert "expected_source_ids" not in payload


@pytest.mark.parametrize("mutate,message", [
    (lambda c: c.update(query="   "), "query"),
    (lambda c: c.update(nodes=[]), "nodes"),
    (lambda c: c["nodes"][0].pop("text"), "text"),
    (lambda c: c["nodes"][0].update(node_id=""), "node_id"),
    (lambda c: c["nodes"][1].update(node_id="n1"), "more than once"),
    (lambda c: c.update(nodes=["not an object"]), "must be an object"),
])
def test_invalid_saved_cases_are_rejected(mutate, message):
    case = json.loads(json.dumps(cases()[0]))
    mutate(case)
    with pytest.raises(ValueError, match=message):
        load().to_budget_payload(case)


def test_successful_retrieval_selects_the_relevant_nodes():
    result = load().evaluate(cases()[0])
    assert result["project"] == "budget-rag"
    assert result["decision"] == "context_ready"
    assert [c["id"] for c in result["context"]] == ["n1", "n2"]
    assert result["metrics"]["source_recall"] == pytest.approx(1.0)
    assert result["metrics"]["source_precision"] == pytest.approx(1.0)


def test_degraded_retrieval_has_no_relevant_nodes_to_select():
    result = load().evaluate(cases()[1])
    selected = {c["id"] for c in result["context"]}
    assert selected <= {"n4", "n5", "n6"}
    assert "source_recall" not in result["metrics"]
    assert "source_precision" not in result["metrics"]


def test_evaluation_is_deterministic():
    adapter = load()
    assert adapter.evaluate(cases()[0]) == adapter.evaluate(cases()[0])


def test_cli_reports_both_cases(capsys):
    assert load().main([str(SAVED)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert list(report) == ["successful_retrieval", "degraded_retrieval"]
    assert report["successful_retrieval"]["decision"] == "context_ready"
