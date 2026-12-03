# Drift Radar

Measure changes in input distributions.

Karthik Coimbatore Varadaraj · v0.1.1

[Lab README](../../README.md) · [Download ZIP](../../../../releases/download/reliable-ai-lab-v0.1.1/drift-radar-v0.1.1.zip)

## What it does

Inputs can change after deployment without an immediate visible change in aggregate metrics.

Run per-feature two-sample KS tests with Holm correction and a standardized Wasserstein effect filter. Those two checks still decide the result. Each feature also gets a population stability index: reference quantile bins, the same edges on the current sample, then the sum of share differences times the log share ratio. A binary or other low-cardinality feature is split at the midpoints between its distinct values, so quantile edges cannot put 0 and 1 in one bin. Empty shares are floored at `1e-4`. The default PSI flag is `0.25`, a monitoring convention rather than a p-value. Separately train a reference/current classifier and report its held-out AUC.

## Run

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m reliable_ai_lab demo drift-radar
python -m reliable_ai_lab sample drift-radar --output input.json
python -m reliable_ai_lab run drift-radar --input input.json --output result.json
python -m reliable_ai_lab serve
```

On Windows, activate with `.venv\Scripts\activate`. The browser app runs at `http://127.0.0.1:8765`. Default examples need no API key or GPU; install the Python dependencies first.

## Inputs

- reference and current: matching numeric matrices
- feature_names: ordered unique feature names
- alpha and minimum_effect: statistical and practical filters for the KS result
- psi_bins: reference quantile bins, from 2 to 20, default 10
- psi_threshold: PSI flag cutoff, from 0 to 10, default 0.25

The `sample` command writes a valid input. See `run()` in the implementation for parameter limits. Matrices use rows for observations and columns in `feature_names` order.

## Try a change

Set current equal to reference. Feature-shift flags and PSI flags should disappear.

Move both masses of a two-point feature closer together, for example from 0 and 10 toward 2 and 8. The KS-plus-Wasserstein check can flag that move while PSI stays 0, because 2 stays in the bin with 0 and 8 stays in the bin with 10. A reference column that never varies does the opposite: changing 5.0 to 5.001 produces a very large PSI. Reversing a binary column from 95 zeros and 5 ones to 5 zeros and 95 ones does not look stable: PSI is about 5.30, while an identical binary window stays at 0.

## Example results

Seed 7, using synthetic or hand-authored data. These results illustrate the code; they are not production benchmarks. Small numeric differences can occur across dependency versions.

| Metric | Result |
|---|---:|
| drifted_features | 2 |
| features | 4 |
| domain_classifier_holdout_auc | 0.758403 |
| reference_rows | 400 |
| current_rows | 400 |
| classifier_holdout_rows | 240 |

PSI on that same window, with 10 bins and a 0.25 cutoff. These are synthetic shares, not a claim that PSI is better or worse than the KS filter.

| Feature | PSI | PSI flag | KS-plus-Wasserstein flag |
|---|---:|---|---|
| prompt_length_normalized | 1.04663 | yes | yes |
| retrieval_similarity | 0.048519 | no | no |
| latency_normalized | 1.32906 | yes | yes |
| answer_length_normalized | 0.078321 | no | no |

The two detectors agree on all four features here: 2 flagged by both, 2 by neither.

## Code and tests

[Implementation](../../reliable_ai_lab/drift_radar.py) · [Tests](../../tests/test_drift_radar.py)

## Limitations

- Detects covariate shift, not concept drift or a measured reduction in model quality. Labels and outcome evaluation are needed for that.
- KS assumptions and Holm correction do not handle repeated sequential monitoring or time-series dependence.
- The domain classifier uses a random holdout; use time-aware splits for temporally dependent data. Thresholds require application-specific validation.
- PSI can miss a change that stays inside one reference bin, and it can treat a tiny change on a constant column as extreme. A PSI flag is not a p-value and does not show that model quality changed.
- `comparison` only counts disagreements on this window. It is not a production benchmark.

## Next work

Add time-aware splits, sequential false-alert controls and labeled outcome evaluation; input drift alone is not concept drift.

## Data and license

The examples contain no employer or customer data. The lab code is MIT-licensed; see [LICENSE](../../LICENSE) and [license scope](../../LICENSE_SCOPE.md). Check third-party data and model licenses before using them.
