# Saved LlamaIndex retrievals into Budget RAG

This example turns retrieval results you have already saved from LlamaIndex into a [Budget RAG](../../projects/budget-rag) payload. LlamaIndex is not imported, not installed, and not required for the rest of the lab.

Karthik Coimbatore Varadaraj · example, not a packaged project

## What it does

A retriever returns nodes with text, identifiers and scores. Budget RAG needs documents with unique ids and text, a query and a word budget. This adapter renames the fields, then calls `reliable_ai_lab.budget_rag.run`. It does not compute a second metric and does not use LlamaIndex's scores: Budget RAG ranks with its own TF-IDF index.

Each saved node becomes one document, keyed by `node_id`. Node identifiers must be unique. `expected_source_ids` refers to node ids, and it is passed through only when the case includes it.

## Run

From the repository root, after the normal install (`python -m pip install -e '.[dev]'`):

```bash
python examples/llamaindex_budget_rag/adapter.py examples/llamaindex_budget_rag/saved_retrievals.json
```

No API key, no LlamaIndex package, and no network call. The JSON file is synthetic and includes two cases:

- `successful_retrieval`: the two relevant nodes are returned with one unrelated node. Budget RAG selects both relevant nodes, with source recall and precision of 1.0.
- `degraded_retrieval`: the nodes returned are off-topic. Budget RAG still reports `context_ready` and selects them. No relevance metrics are reported, because the case supplies no expected ids.

## Use it from Python

```python
import json
from examples.llamaindex_budget_rag import adapter  # run from the repository root

case = json.load(open("my_retrieval.json"))
result = adapter.evaluate(case, word_budget=60)
```

Your saved case needs `query` and `nodes`, where each node has `node_id` and `text`. Optional fields are `score` and `metadata`, which are kept in your file but not used, and `expected_source_ids`.

## Saved shape

| Field | Used for |
|---|---|
| `query` | Budget RAG query (required, nonempty) |
| `nodes[].node_id` | Document id (required, unique) |
| `nodes[].text` | Document text (required, nonempty) |
| `nodes[].score`, `nodes[].metadata` | Not used; LlamaIndex scores and metadata are not sent to Budget RAG |
| `expected_source_ids` | Optional list of node ids for source recall and precision |

The mapping was written for the NodeWithScore shape. If a later LlamaIndex release renames these fields, change the mapping in `adapter.py`.

## What it measures

Budget RAG's output for each case: which nodes fit the word budget, whether any excerpt cleared its similarity cutoff, the decision (`context_ready` or `abstain`), and, when expected ids are given, source recall and precision among the selected nodes.

## What it does not measure

- It does not run LlamaIndex, a retriever, an embedding model, a reranker, or an LLM answer.
- It does not judge whether the retrieved text answers the question.
- Budget RAG's retrieval is lexical. It does not use LlamaIndex's embedding scores.

## A limitation this example exposes

Budget RAG's TF-IDF index does not remove stop words. In the degraded case, the off-topic cafeteria and parking sentences share only the word "and" with the query. That single shared word gives them similarity of about 0.10, above Budget RAG's default cutoff of 0.08, so they are selected. With "and" removed from both the query and the nodes, their similarity is 0.0 and they are not selected.

This is a property of Budget RAG, not of the adapter, and the example does not change it. Read the selected context text before relying on `context_ready`, and treat it as a reason to review Budget RAG's stop-word handling.

## Limitations

- The saved cases are synthetic and hand-written in the NodeWithScore shape. They were not captured from a live index.
- Two cases do not establish how a real retriever behaves.
- Without `expected_source_ids`, the example has no recall or precision to report.
