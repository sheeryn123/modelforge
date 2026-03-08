"""Data drift detection using PSI, KL divergence, KS test, and chi-square.

Computes statistical measures to detect distributional shift between a reference
(training) dataset and a current (production) dataset, both for numerical and
categorical features.
"""
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import stats as sp_stats
import structlog

logger = structlog.get_logger(__name__)

# PSI severity thresholds (industry standard)
PSI_THRESHOLD_LOW = 0.1
PSI_THRESHOLD_MEDIUM = 0.2
PSI_THRESHOLD_HIGH = 0.25

# KS test significance level
KS_ALPHA = 0.05


def population_stability_index(
    reference: np.ndarray,
    current: np.ndarray,
    n_bins: int = 10,
    eps: float = 1e-6,
) -> float:
    """Compute the Population Stability Index (PSI).

    PSI measures the shift between two distributions by comparing
    the proportion of observations in each bin.

    Interpretation:
        PSI < 0.1:  No significant shift
        PSI 0.1-0.2: Moderate shift (investigate)
        PSI > 0.2:  Significant shift (action required)

    Args:
        reference: Reference (training) distribution.
        current: Current (production) distribution.
        n_bins: Number of equal-frequency bins.
        eps: Small constant to avoid division by zero.

    Returns:
        PSI value (non-negative float).
    """
    # Create bins from reference distribution
    breakpoints = np.quantile(reference, np.linspace(0, 1, n_bins + 1))
    breakpoints = np.unique(breakpoints)  # Remove duplicates

    # If too few unique breakpoints, fallback to equal-width bins
    if len(breakpoints) < 3:
        breakpoints = np.linspace(
            min(reference.min(), current.min()) - eps,
            max(reference.max(), current.max()) + eps,
            n_bins + 1,
        )

    # Compute bin proportions
    ref_counts = np.histogram(reference, bins=breakpoints)[0].astype(float)
    cur_counts = np.histogram(current, bins=breakpoints)[0].astype(float)

    # Normalize to proportions
    ref_pct = ref_counts / max(ref_counts.sum(), 1) + eps
    cur_pct = cur_counts / max(cur_counts.sum(), 1) + eps

    # PSI = sum((cur% - ref%) * ln(cur% / ref%))
    psi = np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct))
    return float(max(psi, 0.0))


def kl_divergence(
    reference: np.ndarray,
    current: np.ndarray,
    n_bins: int = 10,
    eps: float = 1e-6,
) -> float:
    """Compute KL divergence from reference to current distribution.

    KL(P || Q) measures how much information is lost when Q (current)
    is used to approximate P (reference).

    Args:
        reference: Reference distribution samples.
        current: Current distribution samples.
        n_bins: Number of bins for histogram approximation.
        eps: Smoothing constant.

    Returns:
        KL divergence value (non-negative float).
    """
    # Create common bins
    all_data = np.concatenate([reference, current])
    breakpoints = np.linspace(all_data.min() - eps, all_data.max() + eps, n_bins + 1)

    ref_hist = np.histogram(reference, bins=breakpoints)[0].astype(float) + eps
    cur_hist = np.histogram(current, bins=breakpoints)[0].astype(float) + eps

    # Normalize
    ref_dist = ref_hist / ref_hist.sum()
    cur_dist = cur_hist / cur_hist.sum()

    # KL(ref || cur) = sum(ref * log(ref / cur))
    kl = np.sum(ref_dist * np.log(ref_dist / cur_dist))
    return float(max(kl, 0.0))


def ks_test(reference: np.ndarray, current: np.ndarray) -> Tuple[float, float]:
    """Perform the two-sample Kolmogorov-Smirnov test.

    The KS statistic measures the maximum distance between the
    empirical CDFs of two samples.

    Args:
        reference: Reference distribution samples.
        current: Current distribution samples.

    Returns:
        Tuple of (ks_statistic, p_value).
    """
    statistic, p_value = sp_stats.ks_2samp(reference, current)
    return float(statistic), float(p_value)


def chi_square_test(
    reference: np.ndarray,
    current: np.ndarray,
    max_categories: int = 50,
) -> Tuple[float, float]:
    """Perform chi-square test for categorical feature drift.

    Compares the frequency distribution of categories between reference
    and current data.

    Args:
        reference: Reference categorical values.
        current: Current categorical values.
        max_categories: Maximum number of categories to consider.

    Returns:
        Tuple of (chi_square_statistic, p_value).
    """
    # Get all unique categories
    all_categories = np.unique(np.concatenate([reference, current]))

    # Limit to most frequent categories
    if len(all_categories) > max_categories:
        ref_counts = {}
        for val in reference:
            ref_counts[val] = ref_counts.get(val, 0) + 1
        sorted_cats = sorted(ref_counts, key=ref_counts.get, reverse=True)
        all_categories = sorted_cats[:max_categories]

    # Count frequencies
    ref_freq = np.zeros(len(all_categories))
    cur_freq = np.zeros(len(all_categories))

    cat_to_idx = {cat: i for i, cat in enumerate(all_categories)}
    for val in reference:
        if val in cat_to_idx:
            ref_freq[cat_to_idx[val]] += 1
    for val in current:
        if val in cat_to_idx:
            cur_freq[cat_to_idx[val]] += 1

    # Normalize to expected frequencies
    total_ref = ref_freq.sum()
    total_cur = cur_freq.sum()

    if total_ref == 0 or total_cur == 0:
        return 0.0, 1.0

    # Scale reference to match current total
    expected = ref_freq * (total_cur / total_ref)

    # Avoid zero expected frequencies
    mask = expected > 0
    if mask.sum() < 2:
        return 0.0, 1.0

    observed = cur_freq[mask]
    expected_filtered = expected[mask]

    chi2, p_value = sp_stats.chisquare(observed, f_exp=expected_filtered)
    return float(chi2), float(p_value)


def jensen_shannon_divergence(
    reference: np.ndarray, current: np.ndarray, n_bins: int = 10, eps: float = 1e-6
) -> float:
    """Compute Jensen-Shannon divergence (symmetric KL variant).

    JSD is bounded [0, ln(2)] and symmetric, making it more robust than KL.
    """
    all_data = np.concatenate([reference, current])
    breakpoints = np.linspace(all_data.min() - eps, all_data.max() + eps, n_bins + 1)

    ref_hist = np.histogram(reference, bins=breakpoints)[0].astype(float) + eps
    cur_hist = np.histogram(current, bins=breakpoints)[0].astype(float) + eps

    ref_dist = ref_hist / ref_hist.sum()
    cur_dist = cur_hist / cur_hist.sum()

    m = 0.5 * (ref_dist + cur_dist)

    kl_pm = np.sum(ref_dist * np.log(ref_dist / m))
    kl_qm = np.sum(cur_dist * np.log(cur_dist / m))

    jsd = 0.5 * kl_pm + 0.5 * kl_qm
    return float(max(jsd, 0.0))


def classify_drift_severity(psi: float) -> str:
    """Classify drift severity based on PSI value."""
    if psi < PSI_THRESHOLD_LOW:
        return "none"
    elif psi < PSI_THRESHOLD_MEDIUM:
        return "low"
    elif psi < PSI_THRESHOLD_HIGH:
        return "medium"
    return "high"


class DriftDetector:
    """Multi-metric drift detection for numerical and categorical features."""

    def __init__(
        self,
        psi_threshold: float = PSI_THRESHOLD_MEDIUM,
        ks_alpha: float = KS_ALPHA,
        n_bins: int = 10,
    ):
        self._psi_threshold = psi_threshold
        self._ks_alpha = ks_alpha
        self._n_bins = n_bins

    def detect_numerical_drift(
        self, reference: np.ndarray, current: np.ndarray, feature_name: str = "feature"
    ) -> Dict[str, Any]:
        """Compute all drift metrics for a numerical feature.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature.

        Returns:
            Dict with PSI, KL divergence, KS test results, and drift classification.
        """
        ref = np.array(reference, dtype=np.float64).flatten()
        cur = np.array(current, dtype=np.float64).flatten()

        # Remove NaN/Inf
        ref = ref[np.isfinite(ref)]
        cur = cur[np.isfinite(cur)]

        if len(ref) < 10 or len(cur) < 10:
            return {
                "feature_name": feature_name,
                "error": "Insufficient data",
                "drift_detected": False,
                "severity": "none",
            }

        psi = population_stability_index(ref, cur, self._n_bins)
        kl = kl_divergence(ref, cur, self._n_bins)
        ks_stat, ks_p = ks_test(ref, cur)
        jsd = jensen_shannon_divergence(ref, cur, self._n_bins)

        drift_detected = psi > self._psi_threshold or ks_p < self._ks_alpha
        severity = classify_drift_severity(psi)

        return {
            "feature_name": feature_name,
            "psi": round(psi, 6),
            "kl_divergence": round(kl, 6),
            "ks_statistic": round(ks_stat, 6),
            "ks_p_value": round(ks_p, 6),
            "jensen_shannon": round(jsd, 6),
            "drift_detected": drift_detected,
            "severity": severity,
            "reference_stats": {
                "mean": float(np.mean(ref)),
                "std": float(np.std(ref)),
                "min": float(np.min(ref)),
                "max": float(np.max(ref)),
                "count": len(ref),
            },
            "current_stats": {
                "mean": float(np.mean(cur)),
                "std": float(np.std(cur)),
                "min": float(np.min(cur)),
                "max": float(np.max(cur)),
                "count": len(cur),
            },
        }

    def detect_categorical_drift(
        self, reference: np.ndarray, current: np.ndarray, feature_name: str = "feature"
    ) -> Dict[str, Any]:
        """Compute drift metrics for a categorical feature.

        Uses chi-square test and PSI adapted for categorical distributions.
        """
        ref = np.array(reference).flatten()
        cur = np.array(current).flatten()

        chi2_stat, chi2_p = chi_square_test(ref, cur)
        drift_detected = chi2_p < self._ks_alpha

        return {
            "feature_name": feature_name,
            "chi_square_statistic": round(chi2_stat, 6),
            "chi_square_p_value": round(chi2_p, 6),
            "drift_detected": drift_detected,
            "severity": "high" if drift_detected and chi2_p < 0.001 else ("medium" if drift_detected else "none"),
            "reference_categories": len(np.unique(ref)),
            "current_categories": len(np.unique(cur)),
        }

    def detect_multivariate_drift(
        self,
        reference: Dict[str, np.ndarray],
        current: Dict[str, np.ndarray],
        categorical_features: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Detect drift across multiple features simultaneously.

        Args:
            reference: Dict mapping feature name to reference data.
            current: Dict mapping feature name to current data.
            categorical_features: List of feature names that are categorical.

        Returns:
            Aggregated drift report.
        """
        categorical = set(categorical_features or [])
        feature_reports = []
        drift_count = 0

        for feature_name in reference:
            if feature_name not in current:
                feature_reports.append({
                    "feature_name": feature_name,
                    "error": "Feature missing from current data",
                    "drift_detected": True,
                    "severity": "high",
                })
                drift_count += 1
                continue

            ref_data = reference[feature_name]
            cur_data = current[feature_name]

            if feature_name in categorical:
                report = self.detect_categorical_drift(ref_data, cur_data, feature_name)
            else:
                report = self.detect_numerical_drift(ref_data, cur_data, feature_name)

            feature_reports.append(report)
            if report.get("drift_detected", False):
                drift_count += 1

        total_features = len(feature_reports)
        drift_rate = drift_count / max(total_features, 1)

        # Overall score: mean PSI across numerical features
        psi_values = [r["psi"] for r in feature_reports if "psi" in r]
        overall_psi = float(np.mean(psi_values)) if psi_values else 0.0

        return {
            "total_features": total_features,
            "drifted_features": drift_count,
            "drift_rate": round(drift_rate, 4),
            "overall_drift_score": round(overall_psi, 6),
            "drift_detected": drift_rate > 0.2 or overall_psi > self._psi_threshold,
            "features": feature_reports,
        }
