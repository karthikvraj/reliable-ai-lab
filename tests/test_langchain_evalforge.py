import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ADAPTER_PATH = ROOT / "examples" / "langchain_evalforge" / "adapter.py"
SAVED_RUNS = ROOT / "examples" / "langchain_evalforge" / "saved_runs.json"


def load():
    spec = importlib.util.spec_from_file_location("langchain_evalforge_adapter", ADAPTER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Message:
    def __init__(self, role, content):
        self.type = role
        self.content = content


def test_adapter_stays_outside_the_core_package_and_does_not_import_langchain():
    assert ADAPTER_PATH.is_file()
    assert "reliable_ai_lab" not in ADAPTER_PATH.parts
    source = ADAPTER_PATH.read_text(encoding="utf-8")
    assert "import langchain" not in source
    assert "langchain" not in sys.modules
    load()
    assert "langchain" not in sys.modules


def test_three_saved_shapes_match_evalforge_and_keep_the_question_out():
    adapter = load()
    runs = json.loads(SAVED_RUNS.read_text(encoding="utf-8"))
    payload = adapter.to_evalforge_payload(runs, seed=7, bootstrap_draws=100)
    assert [row["id"] for row in payload["records"]] == ["flat-1", "qa-1", "chat-1"]
    assert payload["records"][1]["answer"] == "600 seconds"
    assert payload["records"][1]["reference"] == "60 seconds"
    assert "input" not in payload["records"][0]
    assert "query" not in payload["records"][1]
    from reliable_ai_lab.evalforge import run
    direct = run(payload)
    wrapped = adapter.evaluate(runs, seed=7, bootstrap_draws=100)
    assert wrapped == direct
    assert wrapped["project"] == "evalforge"
    assert wrapped["metrics"]["examples"] == 3
    assert wrapped["metrics"]["exact_match"] == pytest.approx(2 / 3)


def test_message_object_and_chat_dict_output():
    adapter = load()
    runs = [{
        "messages": [Message("human", "Who approves?"), Message("assistant", "human approval")],
        "reference": "human approval",
        "confidence": 0.5,
    }]
    payload = adapter.to_evalforge_payload(runs, bootstrap_draws=100)
    assert payload["records"][0]["answer"] == "human approval"
    assert payload["records"][0]["id"] == "run-1"
    nested = adapter.to_evalforge_payload([{
        "outputs": {"output": {"type": "ai", "content": "128 requests"}},
        "reference": "128 requests",
        "confidence": 0.9,
    }], bootstrap_draws=100)
    assert nested["records"][0]["answer"] == "128 requests"


def test_missing_or_ambiguous_fields_are_rejected():
    adapter = load()
    with pytest.raises(ValueError, match="confidence"):
        adapter.to_evalforge_payload([{"output": "x", "reference": "x"}])
    with pytest.raises(ValueError, match="model output"):
        human_only = {"type": "human", "content": "only a question"}
        adapter.to_evalforge_payload([{"reference": "x", "confidence": 1, "messages": [human_only]}])
    with pytest.raises(ValueError, match="reference"):
        adapter.to_evalforge_payload([{"result": "600 seconds", "confidence": 0.2}])
    with pytest.raises(ValueError, match="at least one"):
        adapter.to_evalforge_payload([])


@pytest.mark.parametrize("prediction", [
    {"output": {"content": [{"text": "prediction"}]}},
    {"outputs": {"output": []}},
    {"result": None},
    {"messages": [
        {"role": "assistant", "content": "old answer"},
        {"role": "user", "content": "new question"},
        {"role": "assistant", "content": [{"text": "new answer"}]},
    ]},
    {"messages": [
        {"role": "assistant", "content": "old answer"},
        {"role": "user", "content": "unanswered question"},
    ]},
])
def test_invalid_prediction_cannot_receive_credit(prediction):
    row = {"answer": "ground truth", "reference": "ground truth", "confidence": 1.0, **prediction}
    with pytest.raises(ValueError, match="model output"):
        load().to_evalforge_payload([row])


def test_existing_evalforge_row_preserves_model_answer():
    row = {"answer": "prediction", "reference": "ground truth", "confidence": 0.75}
    record = load().to_evalforge_payload([row])["records"][0]
    assert (record["answer"], record["reference"]) == ("prediction", "ground truth")
