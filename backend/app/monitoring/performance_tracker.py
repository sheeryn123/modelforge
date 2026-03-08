"""Model performance tracking: accuracy, latency, and throughput over time.

Tracks inference performance metrics in rolling windows and computes
trends to detect degradation.
"""
import math
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Deque, Dict, List, Optional, Tuple

import numpy as np
import structlog

from app.config import settings

logger = structlog.get_logger(__name__)


@dataclass
class InferenceRecord:
    """A single inference event record."""
    timestamp: float
    latency_ms: float
    status_code: int
    prediction: Any = None
    ground_truth: Any = None
    is_correct: Optional[bool] = None


@dataclass
class WindowMetrics:
    """Aggregated metrics for a time window."""
    window_start: datetime
    window_end: datetime
    total_requests: int
    error_count: int
    error_rate: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    latency_mean_ms: float
    latency_std_ms: float
    throughput_rps: float
    accuracy: Optional[float] = None
    correct_count: Optional[int] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "window_start": self.window_start.isoformat(),
            "window_end": self.window_end.isoformat(),
            "total_requests": self.total_requests,
            "error_count": self.error_count,
            "error_rate": round(self.error_rate, 6),
            "latency_p50_ms": round(self.latency_p50_ms, 2),
            "latency_p95_ms": round(self.latency_p95_ms, 2),
            "latency_p99_ms": round(self.latency_p99_ms, 2),
            "latency_mean_ms": round(self.latency_mean_ms, 2),
            "latency_std_ms": round(self.latency_std_ms, 2),
            "throughput_rps": round(self.throughput_rps, 2),
            "accuracy": round(self.accuracy, 6) if self.accuracy is not None else None,
        }


class PerformanceTracker:
    """Track inference performance metrics with rolling windows.

    Maintains a bounded buffer of recent inference records and computes
    metrics over configurable time windows.

    Args:
        window_size: Maximum number of records to keep in the rolling buffer.
        window_duration_minutes: Duration of each analysis window.
    """

    def __init__(
        self,
        window_size: int = None,
        window_duration_minutes: int = 60,
    ):
        self._window_size = window_size or settings.PERFORMANCE_WINDOW_SIZE
        self._window_duration = timedelta(minutes=window_duration_minutes)
        self._records: Deque[InferenceRecord] = deque(maxlen=self._window_size)
        self._total_requests = 0
        self._total_errors = 0

    def record(
        self,
        latency_ms: float,
        status_code: int = 200,
        prediction: Any = None,
        ground_truth: Any = None,
    ) -> None:
        """Record a single inference event.

        Args:
            latency_ms: Inference latency in milliseconds.
            status_code: HTTP status code (200=success, 4xx/5xx=error).
            prediction: Model prediction (for accuracy tracking).
            ground_truth: Actual label (for accuracy tracking).
        """
        is_correct = None
        if prediction is not None and ground_truth is not None:
            if isinstance(prediction, np.ndarray):
                is_correct = np.array_equal(prediction, ground_truth)
            else:
                is_correct = prediction == ground_truth

        record = InferenceRecord(
            timestamp=time.time(),
            latency_ms=latency_ms,
            status_code=status_code,
            prediction=prediction,
            ground_truth=ground_truth,
            is_correct=is_correct,
        )
        self._records.append(record)
        self._total_requests += 1
        if status_code >= 400:
            self._total_errors += 1

    def get_current_metrics(self) -> Optional[WindowMetrics]:
        """Compute metrics for the current rolling window."""
        if not self._records:
            return None

        now = time.time()
        cutoff = now - self._window_duration.total_seconds()

        # Filter to window
        window_records = [r for r in self._records if r.timestamp >= cutoff]
        if not window_records:
            return None

        return self._compute_metrics(window_records)

    def get_timeline(self, n_windows: int = 24) -> List[WindowMetrics]:
        """Compute metrics for the last N windows.

        Args:
            n_windows: Number of historical windows to compute.

        Returns:
            List of WindowMetrics, oldest first.
        """
        if not self._records:
            return []

        now = time.time()
        window_seconds = self._window_duration.total_seconds()
        windows = []

        for i in range(n_windows - 1, -1, -1):
            window_end = now - (i * window_seconds)
            window_start = window_end - window_seconds

            records = [
                r for r in self._records
                if window_start <= r.timestamp < window_end
            ]
            if records:
                metrics = self._compute_metrics(records)
                windows.append(metrics)

        return windows

    def get_trend(self, metric_name: str = "latency_p50_ms", n_windows: int = 6) -> Dict[str, Any]:
        """Compute the trend direction for a metric.

        Uses linear regression over the last N windows.

        Returns:
            Dict with slope, direction ("improving", "stable", "degrading"),
            and percent change.
        """
        timeline = self.get_timeline(n_windows)
        if len(timeline) < 3:
            return {"direction": "insufficient_data", "slope": 0.0, "pct_change": 0.0}

        values = [getattr(m, metric_name, None) for m in timeline]
        values = [v for v in values if v is not None]

        if len(values) < 3:
            return {"direction": "insufficient_data", "slope": 0.0, "pct_change": 0.0}

        x = np.arange(len(values), dtype=np.float64)
        y = np.array(values, dtype=np.float64)

        # Linear regression
        slope, intercept = np.polyfit(x, y, 1)

        # Percent change from first to last window
        if values[0] != 0:
            pct_change = ((values[-1] - values[0]) / abs(values[0])) * 100
        else:
            pct_change = 0.0

        # Determine if higher is worse (latency, error_rate) or better (accuracy)
        higher_is_worse = any(
            term in metric_name for term in ["latency", "error", "mse", "loss"]
        )

        if abs(pct_change) < 5:
            direction = "stable"
        elif higher_is_worse:
            direction = "degrading" if slope > 0 else "improving"
        else:
            direction = "improving" if slope > 0 else "degrading"

        return {
            "direction": direction,
            "slope": round(float(slope), 6),
            "pct_change": round(pct_change, 2),
            "current_value": values[-1],
            "window_count": len(values),
        }

    def _compute_metrics(self, records: List[InferenceRecord]) -> WindowMetrics:
        """Compute aggregated metrics from a list of records."""
        latencies = np.array([r.latency_ms for r in records])
        errors = [r for r in records if r.status_code >= 400]

        # Time span
        timestamps = [r.timestamp for r in records]
        start = datetime.fromtimestamp(min(timestamps), tz=timezone.utc)
        end = datetime.fromtimestamp(max(timestamps), tz=timezone.utc)
        duration_seconds = max(max(timestamps) - min(timestamps), 1.0)

        # Accuracy (where ground truth is available)
        labeled = [r for r in records if r.is_correct is not None]
        accuracy = None
        correct_count = None
        if labeled:
            correct_count = sum(1 for r in labeled if r.is_correct)
            accuracy = correct_count / len(labeled)

        return WindowMetrics(
            window_start=start,
            window_end=end,
            total_requests=len(records),
            error_count=len(errors),
            error_rate=len(errors) / max(len(records), 1),
            latency_p50_ms=float(np.percentile(latencies, 50)),
            latency_p95_ms=float(np.percentile(latencies, 95)),
            latency_p99_ms=float(np.percentile(latencies, 99)),
            latency_mean_ms=float(np.mean(latencies)),
            latency_std_ms=float(np.std(latencies)),
            throughput_rps=len(records) / duration_seconds,
            accuracy=accuracy,
            correct_count=correct_count,
        )

    def get_summary(self) -> Dict[str, Any]:
        """Get overall tracker summary statistics."""
        current = self.get_current_metrics()
        return {
            "total_requests_tracked": self._total_requests,
            "total_errors": self._total_errors,
            "buffer_size": len(self._records),
            "buffer_capacity": self._window_size,
            "current_window": current.to_dict() if current else None,
        }
