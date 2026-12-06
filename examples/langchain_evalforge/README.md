# Saved LangChain runs into EvalForge

This example turns runs you have already saved into an [EvalForge](../../projects/evalforge) payload. LangChain is not imported, not installed, and not required for the rest of the lab.

Karthik Coimbatore Varadaraj · example, not a packaged project

## What it does

A chain user often has inputs and outputs on disk: a plain `output` string, a QA triple, or a short chat transcript. EvalForge already scores `reference`, `answer`, and `confidence`. This file only renames those fields and calls `reliable_ai_lab.evalforge.run`.

Question text is optional and is omitted from the scoring record. EvalForge does not grade the question.

## Run

From the repository root, after the normal install (`python -m pip install -e '.[dev]'`):

```bash
python examples/langchain_evalforge/adapter.py examples/langchain_evalforge/saved_runs.json
```

No API key, no LangChain package, and no network call. The JSON file is synthetic.

## Saved shapes

Written against the field names used by LangChain 0.2 and 0.3. This file does not pin either release, because it never imports `langchain` or `langchain-core`. If a later release renames these fields, change the mapping here.

| Shape | Model text | Reference |
|---|---|---|
| Flat pair | `output` (string or `{content}`) | `reference` |
| Runnable / trace dict | `outputs.output` | `reference` |
| QA eval pair | `result` | `answer` |
| Chat transcript | last `ai` or `assistant` message | `reference` |
| Already an EvalForge row | `answer`, when no separate output field is present | `reference` |

`output` is preferred over `result` when both are present. `reference` is preferred over the QA `answer`. Optional `baseline_answer`, `latency_ms`, `cost_usd`, and `group` are copied through. `confidence` is required and is not invented.

In the QA shape, `answer` is the ground truth. In EvalForge, `answer` is the model text. The sample's second row uses that QA meaning: the model said `600 seconds` and the reference is `60 seconds`.

## Try a change

In `saved_runs.json`, set the second row's `result` to `60 seconds` and run the command again. Exact match should rise, because that row was the only mismatch.

## Limitations

- The example does not invoke a chain, a retriever, a model, or LangSmith.
- It does not use LangChain evaluators. Scores are EvalForge's exact match, token F1, calibration, and paired bootstrap.
- Message `content` must be a string. A list of content blocks is rejected.
- A final unanswered question, an unsupported final assistant message, or an invalid explicit output field is rejected. Older replies and reference answers are never substituted for a missing prediction.
- Missing confidence is an error. Supply the score you already stored, including an explicit `0` if you want an uninformative one.
- Exact match is not semantic correctness, and this synthetic file is not a benchmark.
