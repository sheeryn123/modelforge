"""Shadow deployment: duplicate traffic, compare predictions, log discrepancies.

Routes production traffic to both a primary model and a shadow (challenger)
model. The shadow model's predictions are logged but never returned to the
client. Discrepancies are tracked for comparison.
"""
import time
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ShadowPrediction:
    """A single prediction pair from primary and shadow models."""
    request_id: str
    primary_output: Any
    shadow_output: Any
    primary_latency_ms: float
    shadow_latency_ms: float
    is_discrepant: bool
    discrepancy_details: Optional[Dict[str, Any]] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ShadowComparisonReport:
    """Aggregated comparison report between primary and shadow models."""
    deployment_name: str
    primary_model: str
    shadow_model: str
    total_requests: int
    discrepancy_count: int
    discrepancy_rate: float
    primary_latency_p50_ms: float
    primary_latency_p95_ms: float
    shadow_latency_p50_ms: float
    shadow_latency_p95_ms: float
    classification_agreement: Optional[float]
    regression_mae: Optional[float]
    sample_discrepancies: List[Dict[str, Any]]
    recommendation: str


class DiscrepancyDetector:
    """Detects and categorizes discrepancies between primary and shadow predictions."""

    def __init__(
        self,
        classification_threshold: float = 0.0,
        regression_tolerance: float = 0.05,
        relative_tolerance: float = 0.1,
    ):
        self._class_threshold = classification_threshold
        self._reg_tolerance = regression_tolerance
        self._rel_tolerance = relative_tolerance

    def detect(
        self, primary: Any, shadow: Any, task_type: str = "classification"
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """Detect discrepancy between primary and shadow outputs.

        Args:
            primary: Primary model output.
            shadow: Shadow model output.
            task_type: "classification" or "regression".

        Returns:
            Tuple of (is_discrepant, details).
        """
        if task_type == "classification":
            return self._detect_classification(primary, shadow)
        elif task_type == "regression":
            return self._detect_regression(primary, shadow)
        else:
            return self._detect_generic(primary, shadow)

    def _detect_classification(
        self, primary: Any, shadow: Any
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """Detect discrepancy for classification outputs."""
        p_pred = self._extract_prediction(primary)
        s_pred = self._extract_prediction(shadow)

        if p_pred != s_pred:
            p_conf = self._extract_confidence(primary)
            s_conf = self._extract_confidence(shadow)
            return True, {
                "type": "class_mismatch",
                "primary_prediction": p_pred,
                "shadow_prediction": s_pred,
                "primary_confidence": p_conf,
                "shadow_confidence": s_conf,
            }
        return False, None

    def _detect_regression(
        self, primary: Any, shadow: Any
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """Detect discrepancy for regression outputs."""
        p_val = self._extract_numeric(primary)
        s_val = self._extract_numeric(shadow)

        abs_diff = abs(p_val - s_val)
        rel_diff = abs_diff / max(abs(p_val), 1e-10)

        is_discrepant = abs_diff > self._reg_tolerance or rel_diff > self._rel_tolerance

        if is_discrepant:
            return True, {
                "type": "value_mismatch",
                "primary_value": p_val,
                "shadow_value": s_val,
                "absolute_difference": abs_diff,
                "relative_difference": rel_diff,
            }
        return False, None

    def _detect_generic(
        self, primary: Any, shadow: Any
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """Fallback discrepancy detection using equality check."""
        try:
            if isinstance(primary, np.ndarray) and isinstance(shadow, np.ndarray):
                is_close = np.allclose(primary, shadow, atol=self._reg_tolerance)
                if not is_close:
                    return True, {
                        "type": "array_mismatch",
                        "max_diff": float(np.max(np.abs(primary - shadow))),
                    }
                return False, None
            return (primary != shadow, {"type": "value_mismatch"} if primary != shadow else None)
        except Exception:
            return True, {"type": "comparison_error"}

    def _extract_prediction(self, output: Any) -> Any:
        """Extract the predicted class from various output formats."""
        if isinstance(output, dict):
            return output.get("prediction", output.get("class", output.get("label")))
        if isinstance(output, (list, np.ndarray)):
            arr = np.array(output)
            if arr.ndim >= 1:
                return int(np.argmax(arr.flatten()))
        return output

    def _extract_confidence(self, output: Any) -> Optional[float]:
        """Extract confidence score from output."""
        if isinstance(output, dict):
            return output.get("confidence", output.get("probability"))
        if isinstance(output, (list, np.ndarray)):
            arr = np.array(output).flatten()
            return float(np.max(arr))
        return None

    def _extract_numeric(self, output: Any) -> float:
        """Extract a numeric value from output."""
        if isinstance(output, (int, float)):
            return float(output)
        if isinstance(output, dict):
            val = output.get("prediction", output.get("value", 0))
            return float(val)
        if isinstance(output, (list, np.ndarray)):
            return float(np.array(output).flatten()[0])
        return 0.0


class ShadowDeployment:
    """Manages shadow deployment for a single model pair."""

    def __init__(
        self,
        deployment_name: str,
        primary_model_name: str,
        shadow_model_name: str,
        primary_predict_fn: Optional[Callable] = None,
        shadow_predict_fn: Optional[Callable] = None,
        task_type: str = "classification",
        max_log_size: int = 10000,
    ):
        self.deployment_name = deployment_name
        self.primary_model_name = primary_model_name
        self.shadow_model_name = shadow_model_name
        self._primary_fn = primary_predict_fn
        self._shadow_fn = shadow_predict_fn
        self._task_type = task_type
        self._max_log_size = max_log_size
        self._detector = DiscrepancyDetector()
        self._predictions: List[ShadowPrediction] = []
        self._discrepancy_count = 0
        self.created_at = datetime.now(timezone.utc)
        self.is_active = True

    def set_predict_functions(
        self, primary_fn: Callable, shadow_fn: Callable
    ) -> None:
        """Set the prediction functions after initialization."""
        self._primary_fn = primary_fn
        self._shadow_fn = shadow_fn

    def execute(self, input_data: Any, params: Optional[Dict] = None) -> Tuple[Any, ShadowPrediction]:
        """Execute both primary and shadow predictions.

        The primary result is returned to the caller; the shadow result
        is logged for comparison only.

        Args:
            input_data: Input data for both models.
            params: Optional inference parameters.

        Returns:
            Tuple of (primary_output, shadow_prediction_log).
        """
        request_id = str(uuid.uuid4())

        # Primary prediction (always returned)
        start_p = time.perf_counter()
        primary_output = self._primary_fn(input_data, params)
        primary_latency = (time.perf_counter() - start_p) * 1000

        # Shadow prediction (logged only)
        shadow_output = None
        shadow_latency = 0.0
        try:
            start_s = time.perf_counter()
            shadow_output = self._shadow_fn(input_data, params)
            shadow_latency = (time.perf_counter() - start_s) * 1000
        except Exception as e:
            logger.warning("Shadow prediction failed", error=str(e), request_id=request_id)
            shadow_output = {"error": str(e)}
            shadow_latency = (time.perf_counter() - start_s) * 1000

        # Detect discrepancy
        is_discrepant, details = self._detector.detect(
            primary_output, shadow_output, self._task_type
        )

        prediction = ShadowPrediction(
            request_id=request_id,
            primary_output=primary_output,
            shadow_output=shadow_output,
            primary_latency_ms=primary_latency,
            shadow_latency_ms=shadow_latency,
            is_discrepant=is_discrepant,
            discrepancy_details=details,
        )

        # Store prediction log (bounded)
        if len(self._predictions) >= self._max_log_size:
            self._predictions.pop(0)
        self._predictions.append(prediction)

        if is_discrepant:
            self._discrepancy_count += 1

        return primary_output, prediction

    def get_report(self, last_n: Optional[int] = None) -> ShadowComparisonReport:
        """Generate a comparison report between primary and shadow models.

        Args:
            last_n: Only analyze the last N predictions (None = all).
        """
        preds = self._predictions[-last_n:] if last_n else self._predictions

        if not preds:
            return ShadowComparisonReport(
                deployment_name=self.deployment_name,
                primary_model=self.primary_model_name,
                shadow_model=self.shadow_model_name,
                total_requests=0,
                discrepancy_count=0,
                discrepancy_rate=0.0,
                primary_latency_p50_ms=0.0,
                primary_latency_p95_ms=0.0,
                shadow_latency_p50_ms=0.0,
                shadow_latency_p95_ms=0.0,
                classification_agreement=None,
                regression_mae=None,
                sample_discrepancies=[],
                recommendation="INSUFFICIENT_DATA",
            )

        total = len(preds)
        discrepancies = [p for p in preds if p.is_discrepant]
        disc_count = len(discrepancies)
        disc_rate = disc_count / max(total, 1)

        p_latencies = np.array([p.primary_latency_ms for p in preds])
        s_latencies = np.array([p.shadow_latency_ms for p in preds])

        # Classification agreement
        agreement = 1.0 - disc_rate if self._task_type == "classification" else None

        # Regression MAE
        mae = None
        if self._task_type == "regression":
            diffs = []
            for p in preds:
                try:
                    pv = self._detector._extract_numeric(p.primary_output)
                    sv = self._detector._extract_numeric(p.shadow_output)
                    diffs.append(abs(pv - sv))
                except Exception:
                    pass
            if diffs:
                mae = float(np.mean(diffs))

        # Sample discrepancies for review
        sample = [
            {
                "request_id": d.request_id,
                "details": d.discrepancy_details,
                "timestamp": d.timestamp.isoformat(),
            }
            for d in discrepancies[:10]
        ]

        # Recommendation
        if disc_rate < 0.01:
            recommendation = "MODELS_AGREE: Shadow model closely matches primary. Safe to promote."
        elif disc_rate < 0.05:
            recommendation = "MINOR_DIFFERENCES: Small discrepancy rate. Review sample differences."
        elif disc_rate < 0.15:
            recommendation = "MODERATE_DIFFERENCES: Notable discrepancies. Investigate before promoting."
        else:
            recommendation = "SIGNIFICANT_DIFFERENCES: High discrepancy rate. Shadow model may not be ready."

        return ShadowComparisonReport(
            deployment_name=self.deployment_name,
            primary_model=self.primary_model_name,
            shadow_model=self.shadow_model_name,
            total_requests=total,
            discrepancy_count=disc_count,
            discrepancy_rate=round(disc_rate, 4),
            primary_latency_p50_ms=round(float(np.percentile(p_latencies, 50)), 2),
            primary_latency_p95_ms=round(float(np.percentile(p_latencies, 95)), 2),
            shadow_latency_p50_ms=round(float(np.percentile(s_latencies, 50)), 2),
            shadow_latency_p95_ms=round(float(np.percentile(s_latencies, 95)), 2),
            classification_agreement=round(agreement, 4) if agreement is not None else None,
            regression_mae=round(mae, 6) if mae is not None else None,
            sample_discrepancies=sample,
            recommendation=recommendation,
        )
