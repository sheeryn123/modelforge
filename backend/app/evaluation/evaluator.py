"""Automated model evaluation with classification, regression, and custom metrics.

Provides a comprehensive evaluation pipeline that computes standard ML metrics
and supports user-defined metric functions.
"""
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import structlog

logger = structlog.get_logger(__name__)


def accuracy_score(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute classification accuracy."""
    return float(np.mean(y_true == y_pred))


def precision_recall_f1(
    y_true: np.ndarray, y_pred: np.ndarray, average: str = "weighted"
) -> Tuple[float, float, float]:
    """Compute precision, recall, and F1 score.

    Args:
        y_true: Ground truth labels.
        y_pred: Predicted labels.
        average: Averaging method ("micro", "macro", "weighted", "binary").

    Returns:
        Tuple of (precision, recall, f1).
    """
    classes = np.unique(np.concatenate([y_true, y_pred]))

    if average == "binary" or len(classes) == 2:
        # Binary classification
        pos_class = classes[-1]
        tp = float(np.sum((y_pred == pos_class) & (y_true == pos_class)))
        fp = float(np.sum((y_pred == pos_class) & (y_true != pos_class)))
        fn = float(np.sum((y_pred != pos_class) & (y_true == pos_class)))

        precision = tp / max(tp + fp, 1e-10)
        recall = tp / max(tp + fn, 1e-10)
        f1 = 2 * precision * recall / max(precision + recall, 1e-10)
        return precision, recall, f1

    # Multiclass
    precisions = []
    recalls = []
    f1s = []
    supports = []

    for cls in classes:
        tp = float(np.sum((y_pred == cls) & (y_true == cls)))
        fp = float(np.sum((y_pred == cls) & (y_true != cls)))
        fn = float(np.sum((y_pred != cls) & (y_true == cls)))

        p = tp / max(tp + fp, 1e-10)
        r = tp / max(tp + fn, 1e-10)
        f = 2 * p * r / max(p + r, 1e-10)

        precisions.append(p)
        recalls.append(r)
        f1s.append(f)
        supports.append(float(np.sum(y_true == cls)))

    if average == "macro":
        return float(np.mean(precisions)), float(np.mean(recalls)), float(np.mean(f1s))
    elif average == "weighted":
        total = sum(supports)
        weights = [s / max(total, 1e-10) for s in supports]
        wp = sum(p * w for p, w in zip(precisions, weights))
        wr = sum(r * w for r, w in zip(recalls, weights))
        wf = sum(f * w for f, w in zip(f1s, weights))
        return float(wp), float(wr), float(wf)
    else:  # micro
        total_tp = sum(
            float(np.sum((y_pred == cls) & (y_true == cls))) for cls in classes
        )
        total_fp = sum(
            float(np.sum((y_pred == cls) & (y_true != cls))) for cls in classes
        )
        total_fn = sum(
            float(np.sum((y_pred != cls) & (y_true == cls))) for cls in classes
        )
        p = total_tp / max(total_tp + total_fp, 1e-10)
        r = total_tp / max(total_tp + total_fn, 1e-10)
        f = 2 * p * r / max(p + r, 1e-10)
        return float(p), float(r), float(f)


def confusion_matrix(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, Any]:
    """Compute confusion matrix with per-class metrics."""
    classes = sorted(np.unique(np.concatenate([y_true, y_pred])).tolist())
    n_classes = len(classes)
    class_to_idx = {c: i for i, c in enumerate(classes)}

    matrix = np.zeros((n_classes, n_classes), dtype=int)
    for true, pred in zip(y_true, y_pred):
        i = class_to_idx[true]
        j = class_to_idx[pred]
        matrix[i][j] += 1

    return {
        "matrix": matrix.tolist(),
        "classes": [str(c) for c in classes],
        "per_class": {
            str(cls): {
                "true_positive": int(matrix[i][i]),
                "false_positive": int(matrix[:, i].sum() - matrix[i][i]),
                "false_negative": int(matrix[i, :].sum() - matrix[i][i]),
                "support": int(matrix[i, :].sum()),
            }
            for i, cls in enumerate(classes)
        },
    }


def mean_squared_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute mean squared error."""
    return float(np.mean((y_true - y_pred) ** 2))


def root_mean_squared_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute root mean squared error."""
    return float(np.sqrt(mean_squared_error(y_true, y_pred)))


def mean_absolute_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute mean absolute error."""
    return float(np.mean(np.abs(y_true - y_pred)))


def r_squared(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute R-squared (coefficient of determination)."""
    ss_res = np.sum((y_true - y_pred) ** 2)
    ss_tot = np.sum((y_true - np.mean(y_true)) ** 2)
    if ss_tot < 1e-10:
        return 0.0
    return float(1.0 - ss_res / ss_tot)


def mean_absolute_percentage_error(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Compute MAPE, handling zero values."""
    mask = np.abs(y_true) > 1e-10
    if not np.any(mask):
        return 0.0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100)


def log_loss(y_true: np.ndarray, y_proba: np.ndarray, eps: float = 1e-15) -> float:
    """Compute logarithmic loss (cross-entropy).

    Args:
        y_true: Ground truth labels (integer encoded).
        y_proba: Predicted probabilities (shape: [n_samples, n_classes]).
        eps: Clipping epsilon to avoid log(0).
    """
    y_proba = np.clip(y_proba, eps, 1 - eps)
    n_samples = len(y_true)

    if y_proba.ndim == 1:
        # Binary classification
        return float(-np.mean(y_true * np.log(y_proba) + (1 - y_true) * np.log(1 - y_proba)))

    # Multiclass
    log_proba = np.log(y_proba)
    total = 0.0
    for i in range(n_samples):
        total += log_proba[i, int(y_true[i])]
    return float(-total / n_samples)


class ModelEvaluator:
    """Comprehensive model evaluation pipeline.

    Computes standard metrics for classification and regression tasks,
    and supports registering custom metric functions.
    """

    def __init__(self):
        self._custom_metrics: Dict[str, Callable] = {}

    def register_metric(self, name: str, fn: Callable) -> None:
        """Register a custom metric function.

        The function should accept (y_true, y_pred) and return a float.
        """
        self._custom_metrics[name] = fn

    def evaluate_classification(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        y_proba: Optional[np.ndarray] = None,
        average: str = "weighted",
    ) -> Dict[str, Any]:
        """Evaluate a classification model.

        Args:
            y_true: Ground truth labels.
            y_pred: Predicted labels.
            y_proba: Predicted probabilities (for log loss, AUC).
            average: Averaging method for multi-class metrics.

        Returns:
            Dict of metric names to values.
        """
        y_true = np.array(y_true)
        y_pred = np.array(y_pred)

        precision, recall, f1 = precision_recall_f1(y_true, y_pred, average)

        metrics: Dict[str, Any] = {
            "accuracy": accuracy_score(y_true, y_pred),
            "precision": precision,
            "recall": recall,
            "f1_score": f1,
            "sample_count": len(y_true),
            "class_count": len(np.unique(y_true)),
            "confusion_matrix": confusion_matrix(y_true, y_pred),
        }

        if y_proba is not None:
            y_proba = np.array(y_proba)
            metrics["log_loss"] = log_loss(y_true, y_proba)

        # Run custom metrics
        for name, fn in self._custom_metrics.items():
            try:
                metrics[name] = float(fn(y_true, y_pred))
            except Exception as e:
                logger.warning("Custom metric failed", name=name, error=str(e))
                metrics[name] = None

        return metrics

    def evaluate_regression(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
    ) -> Dict[str, Any]:
        """Evaluate a regression model.

        Args:
            y_true: Ground truth values.
            y_pred: Predicted values.

        Returns:
            Dict of metric names to values.
        """
        y_true = np.array(y_true, dtype=np.float64)
        y_pred = np.array(y_pred, dtype=np.float64)

        metrics: Dict[str, Any] = {
            "mse": mean_squared_error(y_true, y_pred),
            "rmse": root_mean_squared_error(y_true, y_pred),
            "mae": mean_absolute_error(y_true, y_pred),
            "r_squared": r_squared(y_true, y_pred),
            "mape": mean_absolute_percentage_error(y_true, y_pred),
            "sample_count": len(y_true),
            "y_true_mean": float(np.mean(y_true)),
            "y_true_std": float(np.std(y_true)),
            "y_pred_mean": float(np.mean(y_pred)),
            "y_pred_std": float(np.std(y_pred)),
            "residual_mean": float(np.mean(y_true - y_pred)),
            "residual_std": float(np.std(y_true - y_pred)),
        }

        # Run custom metrics
        for name, fn in self._custom_metrics.items():
            try:
                metrics[name] = float(fn(y_true, y_pred))
            except Exception as e:
                logger.warning("Custom metric failed", name=name, error=str(e))
                metrics[name] = None

        return metrics

    def evaluate(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        task_type: str = "classification",
        **kwargs,
    ) -> Dict[str, Any]:
        """Unified evaluation entry point.

        Args:
            y_true: Ground truth.
            y_pred: Predictions.
            task_type: "classification" or "regression".

        Returns:
            Evaluation metrics dict.
        """
        if task_type == "classification":
            return self.evaluate_classification(y_true, y_pred, **kwargs)
        elif task_type == "regression":
            return self.evaluate_regression(y_true, y_pred)
        else:
            raise ValueError(f"Unknown task type: {task_type}")

    def compare_models(
        self,
        evaluations: Dict[str, Dict[str, Any]],
        primary_metric: str = "accuracy",
        higher_is_better: bool = True,
    ) -> Dict[str, Any]:
        """Compare evaluation results across multiple models.

        Args:
            evaluations: Dict mapping model name to evaluation metrics.
            primary_metric: The primary metric for ranking.
            higher_is_better: Whether higher values are better.

        Returns:
            Comparison summary with rankings.
        """
        rankings = []
        for model_name, metrics in evaluations.items():
            value = metrics.get(primary_metric)
            if value is not None:
                rankings.append({"model": model_name, "value": value})

        rankings.sort(key=lambda x: x["value"], reverse=higher_is_better)

        return {
            "primary_metric": primary_metric,
            "higher_is_better": higher_is_better,
            "rankings": rankings,
            "best_model": rankings[0]["model"] if rankings else None,
            "evaluations": evaluations,
        }
