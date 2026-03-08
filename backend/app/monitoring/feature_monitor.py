"""Feature importance drift and distribution monitoring.

Tracks per-feature statistics over time and detects when individual
feature distributions shift or their relative importance changes.
"""
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional, Tuple

import numpy as np
import structlog

from app.monitoring.drift_detector import (
    DriftDetector,
    population_stability_index,
    ks_test,
)

logger = structlog.get_logger(__name__)


class FeatureStatistics:
    """Running statistics for a single feature using Welford's online algorithm.

    Computes mean, variance, min, max in a streaming fashion without
    storing all values.
    """

    def __init__(self, name: str, max_history: int = 5000):
        self.name = name
        self._count = 0
        self._mean = 0.0
        self._m2 = 0.0
        self._min = float("inf")
        self._max = float("-inf")
        self._history: Deque[float] = deque(maxlen=max_history)

    @property
    def count(self) -> int:
        return self._count

    @property
    def mean(self) -> float:
        return self._mean

    @property
    def variance(self) -> float:
        if self._count < 2:
            return 0.0
        return self._m2 / (self._count - 1)

    @property
    def std(self) -> float:
        return self.variance ** 0.5

    def update(self, value: float) -> None:
        """Add a new value using Welford's online algorithm."""
        self._count += 1
        delta = value - self._mean
        self._mean += delta / self._count
        delta2 = value - self._mean
        self._m2 += delta * delta2

        self._min = min(self._min, value)
        self._max = max(self._max, value)
        self._history.append(value)

    def update_batch(self, values: np.ndarray) -> None:
        """Add multiple values at once."""
        for v in values.flat:
            self.update(float(v))

    def get_recent_values(self, n: Optional[int] = None) -> np.ndarray:
        """Get the N most recent values."""
        if n is None:
            return np.array(list(self._history))
        return np.array(list(self._history)[-n:])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "count": self._count,
            "mean": round(self._mean, 6),
            "std": round(self.std, 6),
            "min": self._min if self._count > 0 else None,
            "max": self._max if self._count > 0 else None,
        }


class FeatureImportanceTracker:
    """Track feature importance scores over time and detect drift.

    Stores periodic snapshots of feature importance values and compares
    them to detect when the model's reliance on features changes.
    """

    def __init__(self, max_snapshots: int = 100):
        self._snapshots: List[Dict[str, float]] = []
        self._timestamps: List[datetime] = []
        self._max_snapshots = max_snapshots

    def record_importance(self, importances: Dict[str, float]) -> None:
        """Record a snapshot of feature importance values.

        Args:
            importances: Mapping of feature name to importance score.
        """
        if len(self._snapshots) >= self._max_snapshots:
            self._snapshots.pop(0)
            self._timestamps.pop(0)

        self._snapshots.append(importances)
        self._timestamps.append(datetime.now(timezone.utc))

    def detect_importance_drift(
        self,
        window_size: int = 10,
        threshold: float = 0.15,
    ) -> Dict[str, Any]:
        """Detect drift in feature importance compared to baseline.

        Compares the average importance in the last ``window_size`` snapshots
        against the first ``window_size`` snapshots (baseline).

        Args:
            window_size: Number of snapshots for each comparison window.
            threshold: Minimum absolute change in rank-normalized importance
                       to flag as drifted.

        Returns:
            Dict with per-feature drift info and summary.
        """
        if len(self._snapshots) < 2 * window_size:
            return {"error": "Insufficient snapshots", "drifted_features": []}

        baseline = self._snapshots[:window_size]
        recent = self._snapshots[-window_size:]

        # Compute average importance per feature
        all_features = set()
        for snap in self._snapshots:
            all_features.update(snap.keys())

        baseline_avg = {}
        recent_avg = {}
        for feat in all_features:
            b_vals = [s.get(feat, 0.0) for s in baseline]
            r_vals = [s.get(feat, 0.0) for s in recent]
            baseline_avg[feat] = float(np.mean(b_vals))
            recent_avg[feat] = float(np.mean(r_vals))

        # Normalize to rank-order
        baseline_total = sum(baseline_avg.values()) or 1
        recent_total = sum(recent_avg.values()) or 1

        feature_drifts = []
        for feat in sorted(all_features):
            b_norm = baseline_avg[feat] / baseline_total
            r_norm = recent_avg[feat] / recent_total
            change = r_norm - b_norm

            feature_drifts.append({
                "feature": feat,
                "baseline_importance": round(baseline_avg[feat], 6),
                "recent_importance": round(recent_avg[feat], 6),
                "baseline_normalized": round(b_norm, 6),
                "recent_normalized": round(r_norm, 6),
                "absolute_change": round(abs(change), 6),
                "drifted": abs(change) > threshold,
            })

        drifted = [f for f in feature_drifts if f["drifted"]]

        return {
            "total_features": len(all_features),
            "drifted_features": [f["feature"] for f in drifted],
            "drift_count": len(drifted),
            "details": feature_drifts,
            "baseline_window": window_size,
            "recent_window": window_size,
            "threshold": threshold,
        }

    def get_importance_timeline(self, feature_name: str) -> List[Dict[str, Any]]:
        """Get the importance history for a specific feature."""
        return [
            {
                "timestamp": ts.isoformat(),
                "importance": snap.get(feature_name, 0.0),
            }
            for snap, ts in zip(self._snapshots, self._timestamps)
        ]


class FeatureMonitor:
    """Monitor feature distributions and importance across a deployment.

    Combines per-feature running statistics, drift detection against
    reference data, and importance tracking.
    """

    def __init__(self, reference_data: Optional[Dict[str, np.ndarray]] = None):
        self._feature_stats: Dict[str, FeatureStatistics] = {}
        self._reference_data = reference_data or {}
        self._drift_detector = DriftDetector()
        self._importance_tracker = FeatureImportanceTracker()

    def set_reference(self, reference: Dict[str, np.ndarray]) -> None:
        """Set or update the reference distribution for each feature."""
        self._reference_data = reference
        logger.info("Reference data set", features=list(reference.keys()))

    def record_observation(self, features: Dict[str, float]) -> None:
        """Record a single observation across all features.

        Args:
            features: Mapping of feature name to observed value.
        """
        for name, value in features.items():
            if name not in self._feature_stats:
                self._feature_stats[name] = FeatureStatistics(name)
            self._feature_stats[name].update(value)

    def record_batch(self, feature_data: Dict[str, np.ndarray]) -> None:
        """Record a batch of observations.

        Args:
            feature_data: Mapping of feature name to array of values.
        """
        for name, values in feature_data.items():
            if name not in self._feature_stats:
                self._feature_stats[name] = FeatureStatistics(name)
            self._feature_stats[name].update_batch(np.array(values))

    def check_drift(
        self,
        features: Optional[List[str]] = None,
        min_samples: int = 100,
    ) -> Dict[str, Any]:
        """Check drift for all (or specified) features against reference.

        Args:
            features: Specific features to check (None = all with reference).
            min_samples: Minimum observations needed to run drift check.

        Returns:
            Drift report for each feature.
        """
        check_features = features or list(self._reference_data.keys())
        results = {}

        for feat in check_features:
            if feat not in self._reference_data:
                results[feat] = {"error": "No reference data"}
                continue
            if feat not in self._feature_stats:
                results[feat] = {"error": "No current data"}
                continue

            stats = self._feature_stats[feat]
            if stats.count < min_samples:
                results[feat] = {"error": f"Insufficient data ({stats.count} < {min_samples})"}
                continue

            current = stats.get_recent_values()
            reference = self._reference_data[feat]

            results[feat] = self._drift_detector.detect_numerical_drift(
                reference, current, feature_name=feat
            )

        # Summary
        drifted = [k for k, v in results.items() if v.get("drift_detected", False)]
        return {
            "features": results,
            "total_checked": len(results),
            "drifted_count": len(drifted),
            "drifted_features": drifted,
        }

    def record_importance(self, importances: Dict[str, float]) -> None:
        """Record a feature importance snapshot."""
        self._importance_tracker.record_importance(importances)

    def check_importance_drift(self, **kwargs) -> Dict[str, Any]:
        """Check for feature importance drift."""
        return self._importance_tracker.detect_importance_drift(**kwargs)

    def get_stats_summary(self) -> Dict[str, Any]:
        """Get current statistics for all monitored features."""
        return {
            name: stats.to_dict()
            for name, stats in sorted(self._feature_stats.items())
        }
