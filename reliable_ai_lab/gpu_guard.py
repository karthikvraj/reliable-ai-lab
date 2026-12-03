"""Reference-only anomaly training, held-out calibration, and robust deviations.

Two detectors share one fitting/calibration split:

- ``isolation_forest`` (default): scikit-learn Isolation Forest. Higher
  ``-score_samples`` is more anomalous.
- ``mad``: maximum per-feature robust z-score. Location is the training
  median and scale is ``1.4826 * MAD``, floored at ``1e-8``.

Both turn scores into rank p-values on the held-out calibration rows and flag
a current row when that p-value is at most ``alpha``. Optional labels are
used only to score the flags. They are never fit.
"""
from __future__ import annotations
import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import precision_recall_fscore_support
from .common import matrix, integer, number, text

DETECTORS = ("isolation_forest", "mad")
_MAD_TO_SIGMA = 1.4826


def _split_reference(reference, seed):
    order = np.random.default_rng(seed).permutation(len(reference))
    cut = int(len(reference) * 0.6)
    return reference[order[:cut]], reference[order[cut:]]


def _rank_pvalues(calibration_scores, scores):
    # Larger score = more anomalous. The +1 counts the row being tested.
    width = len(calibration_scores) + 1
    return np.array([(1 + np.sum(calibration_scores >= score)) / width for score in scores])


def _robust_location(train):
    center = np.median(train, axis=0)
    scale = np.maximum(_MAD_TO_SIGMA * np.median(np.abs(train - center), axis=0), 1e-8)
    return center, scale


def _max_robust_z(rows, center, scale):
    return np.max(np.abs((rows - center) / scale), axis=1)


def _score_detector(name, train, calibration, current, seed):
    if name == "isolation_forest":
        model = IsolationForest(n_estimators=120, random_state=seed, contamination="auto", n_jobs=1).fit(train)
        return -model.score_samples(calibration), -model.score_samples(current)
    center, scale = _robust_location(train)
    return _max_robust_z(calibration, center, scale), _max_robust_z(current, center, scale)


def _classification(flagged, labels):
    precision, recall, f1, _ = precision_recall_fscore_support(labels, flagged, average="binary", zero_division=0)
    return {"precision": float(precision), "recall": float(recall), "f1": float(f1)}


def _detector_metrics(flagged, labels):
    metrics = {"flagged_rows": int(flagged.sum()), "flagged_fraction": float(flagged.mean())}
    if labels is not None:
        metrics.update(_classification(flagged, labels))
    return metrics


def run(payload: dict) -> dict:
    reference = matrix(payload.get("reference"), "reference", 50)
    current = matrix(payload.get("current"), "current", 1)
    if reference.shape[1] != current.shape[1]:
        raise ValueError("reference and current must have matching columns")
    names = payload.get("feature_names")
    if not isinstance(names, list) or len(names) != reference.shape[1]:
        raise ValueError("feature_names must match the matrix columns")
    names = [text(n, "feature name", 100) for n in names]
    if len(set(names)) != len(names):
        raise ValueError("feature_names must be unique")
    alpha = number(payload.get("alpha", 0.05), "alpha", 0.001, 0.5)
    seed = integer(payload.get("seed", 7), "seed", 0, 1000000)
    detector = payload.get("detector", "isolation_forest")
    if detector not in DETECTORS:
        raise ValueError("detector must be isolation_forest or mad")
    labels = payload.get("labels")
    if labels is not None:
        labels = np.asarray(labels)
        if labels.shape != (len(current),) or not np.isin(labels, [0, 1]).all():
            raise ValueError("labels must be one binary label per current row")
    train, calibration = _split_reference(reference, seed)
    center, scale = _robust_location(train)
    deviations = np.abs((current - center) / scale)
    by_name = {}
    for name in DETECTORS:
        calibration_scores, scores = _score_detector(name, train, calibration, current, seed)
        pvalues = _rank_pvalues(calibration_scores, scores)
        flagged = pvalues <= alpha
        by_name[name] = {"scores": scores, "pvalues": pvalues, "flagged": flagged}
    selected = by_name[detector]
    flagged, pvalues, scores = selected["flagged"], selected["pvalues"], selected["scores"]
    rows = []
    for i in np.argsort(pvalues, kind="stable")[:min(20, len(current))]:
        top = np.argsort(-deviations[i])[:3]
        rows.append({"row": int(i), "flagged": bool(flagged[i]), "rank_p_value": float(pvalues[i]),
                     "anomaly_score": float(scores[i]),
                     "largest_deviations": [{"feature": names[j], "robust_z": float(deviations[i, j])} for j in top]})
    if_flags = by_name["isolation_forest"]["flagged"]
    mad_flags = by_name["mad"]["flagged"]
    metrics = {"flagged_rows": int(flagged.sum()), "current_rows": len(current),
               "flagged_fraction": float(flagged.mean()), "training_rows": len(train),
               "calibration_rows": len(calibration), "minimum_attainable_p_value": 1 / (len(calibration) + 1)}
    if labels is not None:
        metrics.update(_classification(flagged, labels))
    comparison = {
        "alpha": alpha,
        "isolation_forest": _detector_metrics(if_flags, labels),
        "mad": _detector_metrics(mad_flags, labels),
        "agreement": {
            "both_flagged": int(np.sum(if_flags & mad_flags)),
            "only_isolation_forest": int(np.sum(if_flags & ~mad_flags)),
            "only_mad": int(np.sum(~if_flags & mad_flags)),
            "neither": int(np.sum(~if_flags & ~mad_flags)),
        },
    }
    return {"project": "gpu-guard", "detector": detector, "decision": "review_anomalies" if flagged.any() else "no_anomaly_flag",
            "metrics": metrics, "comparison": comparison, "ranked_rows": rows, "all_flags": flagged.tolist(),
            "limitations": ["Rank calibration assumes exchangeable healthy reference and future healthy samples; telemetry autocorrelation or drift can invalidate it.",
                            "The alpha setting is per-sample, not a fleet-wide false-alert guarantee.",
                            "Largest deviations explain observed metrics, not causal attribution. No GPU driver access or production telemetry collector is included.",
                            "The mad detector uses the maximum per-feature robust z from the training median and 1.4826 * MAD (floor 1e-8). It misses joint anomalies that stay inside each marginal range, and a near-constant training column can dominate the score.",
                            "comparison counts disagreements on this window after one shared split. It is not a production benchmark and does not show that either detector is better."]}


def sample(seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    center = np.array([65, 72, 0.15, 45, 250])
    scale = np.array([8, 5, 0.04, 6, 20])
    reference = rng.normal(center, scale, (500, 5))
    healthy = rng.normal(center, scale, (80, 5))
    abnormal = rng.normal(center + [15, 15, 0.35, 35, 90], scale, (20, 5))
    return {"_provenance": "Seeded synthetic GPU-like telemetry, not hardware measurements.", "seed": seed, "alpha": 0.05,
            "detector": "isolation_forest",
            "feature_names": ["utilization_pct", "memory_pct", "retransmit_pct", "batch_latency_ms", "power_w"],
            "reference": reference.tolist(), "current": np.vstack([healthy, abnormal]).tolist(), "labels": [0] * 80 + [1] * 20}
