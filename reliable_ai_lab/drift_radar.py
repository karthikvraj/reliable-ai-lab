"""Distribution-shift checks plus a held-out reference/current classifier.

The KS-plus-Wasserstein flags decide the result. Population stability index is
reported beside them. PSI bins a high-cardinality reference by quantiles. A
low-cardinality feature, such as a binary column, is split at the midpoints
between its distinct values so those values do not collapse into one bin. Empty
shares are floored at 1e-4. A PSI of 0.25 is a common monitoring convention,
not a p-value and not evidence that a model got worse.
"""
from __future__ import annotations
import numpy as np
from scipy.stats import ks_2samp, wasserstein_distance
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from .common import matrix, number, integer, text

_PSI_FLOOR = 1e-4


def _psi_from_counts(reference_counts, current_counts) -> float:
    reference = np.asarray(reference_counts, dtype=float)
    current = np.asarray(current_counts, dtype=float)
    if reference.shape != current.shape or reference.ndim != 1 or not len(reference):
        raise ValueError("PSI counts must be nonempty vectors of the same length")
    if (reference < 0).any() or (current < 0).any() or reference.sum() <= 0 or current.sum() <= 0:
        raise ValueError("PSI counts must be nonnegative and each total must be positive")
    reference = np.maximum(reference / reference.sum(), _PSI_FLOOR)
    current = np.maximum(current / current.sum(), _PSI_FLOOR)
    reference = reference / reference.sum()
    current = current / current.sum()
    return float(np.sum((current - reference) * np.log(current / reference)))


def _psi_edges(reference: np.ndarray, bins: int) -> np.ndarray:
    """Edges that keep distinct low-cardinality values in separate bins.

    Quantile edges of a binary sample often reduce to ``[0, 1]``. ``np.histogram``
    closes its last bin, so both values land in that one bin and PSI becomes 0.
    """
    distinct = np.unique(reference)
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    if distinct.size < 2 or edges.size < 2:
        value = float(distinct[0])
        return np.array([value, np.nextafter(value, np.inf)])
    if distinct.size <= bins and edges.size <= distinct.size:
        midpoints = (distinct[:-1] + distinct[1:]) / 2.0
        left = np.nextafter(distinct[0], -np.inf)
        right = np.nextafter(distinct[-1], np.inf)
        return np.concatenate(([left], midpoints, [right]))
    return edges


def population_stability_index(reference, current, bins: int = 10) -> float:
    """PSI for one numeric feature. Reference values define the bins."""
    reference = np.asarray(reference, dtype=float).ravel()
    current = np.asarray(current, dtype=float).ravel()
    if reference.size < 2 or current.size < 1 or not np.isfinite(reference).all() or not np.isfinite(current).all():
        raise ValueError("PSI inputs must be finite, with at least two reference values")
    if not 2 <= bins <= 20:
        raise ValueError("PSI bins must be from 2 to 20")
    edges = _psi_edges(reference, bins)
    reference_counts, _ = np.histogram(reference, bins=edges)
    current_counts, _ = np.histogram(current, bins=edges)
    reference_counts = np.append(reference_counts, reference.size - reference_counts.sum())
    current_counts = np.append(current_counts, current.size - current_counts.sum())
    return _psi_from_counts(reference_counts, current_counts)


def holm_adjust(pvalues: list[float]) -> list[float]:
    p = np.asarray(pvalues, dtype=float)
    if p.ndim != 1 or not len(p) or not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
        raise ValueError("pvalues must be finite values in [0,1]")
    order = np.argsort(p)
    adjusted = np.empty(len(p))
    running = 0.0
    for rank, index in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * float(p[index])))
        adjusted[index] = running
    return adjusted.tolist()


def run(payload: dict) -> dict:
    reference = matrix(payload.get("reference"), "reference", 30)
    current = matrix(payload.get("current"), "current", 30)
    if reference.shape[1] != current.shape[1]:
        raise ValueError("reference and current columns must match")
    names = payload.get("feature_names")
    if not isinstance(names, list) or len(names) != reference.shape[1]:
        raise ValueError("feature_names must match the matrix columns")
    names = [text(n, "feature name", 100) for n in names]
    if len(set(names)) != len(names):
        raise ValueError("feature_names must be unique")
    alpha = number(payload.get("alpha", 0.05), "alpha", 0.0001, 0.5)
    effect_min = number(payload.get("minimum_effect", 0.25), "minimum_effect", 0, 100)
    psi_bins = integer(payload.get("psi_bins", 10), "psi_bins", 2, 20)
    psi_threshold = number(payload.get("psi_threshold", 0.25), "psi_threshold", 0, 10)
    seed = integer(payload.get("seed", 7), "seed", 0, 1000000)
    features, raw_p = [], []
    for i, name in enumerate(names):
        a, b = reference[:, i], current[:, i]
        ks = ks_2samp(a, b, method="auto")
        scale = max(float(np.std(a)), 1e-8)
        distance = float(wasserstein_distance(a, b) / scale)
        raw_p.append(float(ks.pvalue))
        psi = population_stability_index(a, b, psi_bins)
        features.append({"feature": name, "ks_statistic": float(ks.statistic),
                         "raw_p_value": float(ks.pvalue), "wasserstein_reference_std_units": distance,
                         "psi": psi})
    corrected = holm_adjust(raw_p)
    for feature, p in zip(features, corrected):
        feature["holm_p_value"] = p
        feature["drift_flag"] = bool(p < alpha and feature["wasserstein_reference_std_units"] >= effect_min)
        feature["psi_flag"] = bool(feature["psi"] >= psi_threshold)
    x = np.vstack([reference, current])
    y = np.array([0] * len(reference) + [1] * len(current))
    train_x, test_x, train_y, test_y = train_test_split(x, y, test_size=0.3, random_state=seed, stratify=y)
    classifier = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=seed, class_weight="balanced"))
    classifier.fit(train_x, train_y)
    auc = float(roc_auc_score(test_y, classifier.predict_proba(test_x)[:, 1]))
    flags = sum(f["drift_flag"] for f in features)
    psi_flags = sum(f["psi_flag"] for f in features)
    ks_only = sum(f["drift_flag"] and not f["psi_flag"] for f in features)
    psi_only = sum(f["psi_flag"] and not f["drift_flag"] for f in features)
    both = sum(f["drift_flag"] and f["psi_flag"] for f in features)
    neither = len(features) - both - ks_only - psi_only
    return {"project": "drift-radar", "decision": "distribution_shift_detected" if flags else "no_feature_shift_flag",
            "metrics": {"drifted_features": flags, "features": len(names), "domain_classifier_holdout_auc": auc,
                        "reference_rows": len(reference), "current_rows": len(current), "classifier_holdout_rows": len(test_y),
                        "psi_flagged_features": psi_flags, "psi_threshold": psi_threshold, "psi_bins": psi_bins},
            "comparison": {"ks_wasserstein_flags": flags, "psi_flags": psi_flags,
                           "agreement": {"both": both, "only_ks_wasserstein": ks_only, "only_psi": psi_only, "neither": neither}},
            "features": features,
            "limitations": ["Detects covariate shift, not concept drift or a measured reduction in model quality. Labels and outcome evaluation are needed for that.",
                            "KS assumptions and Holm correction do not handle repeated sequential monitoring or time-series dependence.",
                            "The domain classifier uses a random holdout; use time-aware splits for temporally dependent data. Thresholds require application-specific validation.",
                            "PSI uses reference quantile bins, except a low-cardinality feature is split at the midpoints between its distinct values. The default threshold 0.25 is a monitoring convention, not a significance test. A move that stays inside one of those bins can look stable, and a constant reference column makes any new value look like a bin change.",
                            "comparison counts KS-plus-Wasserstein flags against PSI flags on this window. It is not a production benchmark, and neither flag shows that model quality changed."]}


def sample(seed: int = 7) -> dict:
    rng = np.random.default_rng(seed)
    reference = rng.normal(size=(400, 4))
    current = rng.normal(size=(400, 4))
    current[:, 0] += 1.0
    current[:, 2] *= 1.9
    return {"_provenance": "Seeded synthetic feature distributions, not customer model data.", "seed": seed,
            "feature_names": ["prompt_length_normalized", "retrieval_similarity", "latency_normalized", "answer_length_normalized"],
            "reference": reference.tolist(), "current": current.tolist()}
