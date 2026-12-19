# Reliable AI Benchmark Plan

Reliable AI Lab includes demonstrations and tests, but synthetic examples should not be presented as production benchmarks. This document defines the path toward reproducible benchmark artifacts.

## Benchmark families

| Track | Example failure | Candidate measures |
|---|---|---|
| Grounding | changed number, missing citation, reversed negation | detection rate, false-positive rate, abstention/review rate |
| Retrieval | relevant evidence dropped under a context budget | recall@k, precision@k, hit rate, budget utilization |
| Agents | invalid references or unauthorized actions | violation detection, valid-plan rate, repair success, stop correctness |
| Drift | deployed inputs differ from reference data | detection power, false-alarm rate, calibration sensitivity |
| GPU / inference | telemetry anomaly or capacity loss | anomaly detection, latency/queue error, calibration error |
| Rollout | canary regression | correct continue/pause/rollback decision across staged windows |

## Rules for benchmark claims

- Separate fitting, calibration and evaluation data when a method learns thresholds or parameters.
- Include negative and no-change cases, not only failures that are easy to detect.
- Record seeds, versions, inputs and configuration.
- Report limitations and counterexamples.
- Do not infer production performance from synthetic scenarios.
- Prefer machine-readable result files that can be compared across releases.

## Contribution opportunities

Contributors can add scenario packs, metrics, baselines or analysis scripts. A benchmark PR should state the hypothesis, data origin/license, expected outcome and how to reproduce the result.


## Current executable benchmark

Version 0.2.0 introduces the first executable benchmark harness for grounding and retrieval regression cases.

Run:

```bash
python -m reliable_ai_lab benchmark
python -m reliable_ai_lab benchmark --output benchmark-results.json
```

The output uses schema version `1.0` and records the project version, fixture provenance, expected and observed outcomes, and aggregate pass counts. The initial harness intentionally measures only whether the current implementation reproduces expected behavior on the shipped synthetic fixtures.

Future benchmark contributions should expand scenario diversity before treating aggregate metrics as comparative evidence.

## External scenario packs

Contributors can add grounding cases without editing the bundled benchmark. A pack is one JSON object with schema version `1.0`:

```json
{
  "schema_version": "1.0",
  "pack_id": "my-grounding-pack",
  "provenance": "Synthetic cases written by the contributor; no customer data.",
  "sources": [{"id": "queue", "text": "The inference queue limit is 128 requests."}],
  "cases": [
    {"id": "supported", "track": "grounding", "claim": "The inference queue limit is 128 requests.",
     "source_ids": ["queue"], "expected_status": "lexically_supported"}
  ]
}
```

Rules:

- Top-level fields are `schema_version`, `pack_id`, `provenance`, `sources` and `cases`. Case fields are `id`, `track`, `claim`, `source_ids` and `expected_status`. Any other field is rejected.
- `pack_id` is 2 to 64 lowercase letters, digits or hyphens. The first character must be a letter or digit. Case IDs are unique.
- Each record in `sources` requires a unique `id` and `text`. No other source fields are accepted. A pack is self-contained and does not read the bundled sources.
- `track` must be `grounding`. The retrieval track is not yet supported for packs.
- `expected_status` must be one of the statuses `evidence_gate.check_claim` returns: `lexically_supported`, `numeric_review`, `negation_review`, `association_review`, `insufficient_evidence`, `invalid_citation`, `uncited`.
- A citation to a source the pack does not define is allowed only when `expected_status` is `invalid_citation`.

Run it:

```bash
python -m reliable_ai_lab benchmark --pack my-grounding-pack.json
python -m reliable_ai_lab benchmark --pack my-grounding-pack.json --output pack-results.json
```

The output uses the same `tracks` and `summary` shape as the bundled benchmark. It also records `pack_sha256`, a hash of the canonical pack JSON, and marks the result `external_pack: true` with `comparable_to_bundled: false`.

External results are not comparable to the bundled benchmark or to other packs unless the pack, its sources, the software version and the configuration are all shared and controlled. The grounding checks are lexical heuristics, not semantic truth checks, so a passing pack shows only that the listed cases behave as the author expected. The worked example is `examples/benchmark_packs/grounding-mixed.json`; its `demo-fail-1` case is intentionally wrong, to show a failing row.
