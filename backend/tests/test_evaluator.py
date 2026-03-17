"""Tests for model evaluation: classification and regression metrics."""
import numpy as np
import pytest
from app.evaluation.evaluator import (
    ModelEvaluator,
    accuracy_score,
    confusion_matrix,
    log_loss,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_f1,
    r_squared,
    root_mean_squared_error,
)


class TestClassificationMetrics:
    def test_accuracy_perfect(self):
        y_true = np.array([0, 1, 1, 0])
        y_pred = np.array([0, 1, 1, 0])
        assert accuracy_score(y_true, y_pred) == 1.0

    def test_accuracy_half(self):
        y_true = np.array([0, 1, 0, 1])
        y_pred = np.array([0, 0, 0, 0])
        assert accuracy_score(y_true, y_pred) == 0.5

    def test_precision_recall_binary(self):
        y_true = np.array([1, 1, 0, 0, 1, 0])
        y_pred = np.array([1, 0, 0, 0, 1, 1])
        p, r, f1 = precision_recall_f1(y_true, y_pred, average="binary")
        # TP=2, FP=1, FN=1
        assert abs(p - 2/3) < 0.01
        assert abs(r - 2/3) < 0.01

    def test_precision_recall_multiclass(self):
        y_true = np.array([0, 1, 2, 0, 1, 2])
        y_pred = np.array([0, 1, 1, 0, 2, 2])
        p, r, f1 = precision_recall_f1(y_true, y_pred, average="macro")
        assert 0 < p <= 1
        assert 0 < r <= 1
        assert 0 < f1 <= 1

    def test_confusion_matrix(self):
        y_true = np.array([0, 0, 1, 1])
        y_pred = np.array([0, 1, 0, 1])
        cm = confusion_matrix(y_true, y_pred)
        assert cm["matrix"] == [[1, 1], [1, 1]]
        assert len(cm["classes"]) == 2

    def test_log_loss_perfect(self):
        y_true = np.array([0, 1])
        y_proba = np.array([[0.99, 0.01], [0.01, 0.99]])
        ll = log_loss(y_true, y_proba)
        assert ll < 0.05

    def test_log_loss_bad(self):
        y_true = np.array([0, 1])
        y_proba = np.array([[0.01, 0.99], [0.99, 0.01]])
        ll = log_loss(y_true, y_proba)
        assert ll > 2.0


class TestRegressionMetrics:
    def test_mse_zero(self):
        y = np.array([1.0, 2.0, 3.0])
        assert mean_squared_error(y, y) == 0.0

    def test_rmse(self):
        y_true = np.array([1.0, 2.0, 3.0])
        y_pred = np.array([1.0, 2.0, 4.0])  # Off by 1 on last
        rmse = root_mean_squared_error(y_true, y_pred)
        assert abs(rmse - np.sqrt(1/3)) < 0.001

    def test_mae(self):
        y_true = np.array([1.0, 2.0, 3.0])
        y_pred = np.array([1.5, 2.5, 3.5])
        mae = mean_absolute_error(y_true, y_pred)
        assert abs(mae - 0.5) < 0.001

    def test_r_squared_perfect(self):
        y = np.array([1.0, 2.0, 3.0])
        assert abs(r_squared(y, y) - 1.0) < 0.001

    def test_r_squared_bad(self):
        y_true = np.array([1.0, 2.0, 3.0])
        y_pred = np.array([3.0, 1.0, 2.0])
        r2 = r_squared(y_true, y_pred)
        assert r2 < 0


class TestModelEvaluator:
    def test_evaluate_classification(self):
        evaluator = ModelEvaluator()
        y_true = np.array([0, 1, 1, 0, 1])
        y_pred = np.array([0, 1, 0, 0, 1])

        metrics = evaluator.evaluate_classification(y_true, y_pred)
        assert "accuracy" in metrics
        assert "precision" in metrics
        assert "recall" in metrics
        assert "f1_score" in metrics
        assert "confusion_matrix" in metrics

    def test_evaluate_regression(self):
        evaluator = ModelEvaluator()
        y_true = np.random.randn(100)
        y_pred = y_true + np.random.randn(100) * 0.1

        metrics = evaluator.evaluate_regression(y_true, y_pred)
        assert "mse" in metrics
        assert "rmse" in metrics
        assert "mae" in metrics
        assert "r_squared" in metrics
        assert metrics["r_squared"] > 0.5

    def test_custom_metric(self):
        evaluator = ModelEvaluator()
        evaluator.register_metric("custom_acc", lambda yt, yp: float(np.mean(yt == yp)))

        y_true = np.array([0, 1, 1, 0])
        y_pred = np.array([0, 1, 1, 0])
        metrics = evaluator.evaluate_classification(y_true, y_pred)
        assert metrics["custom_acc"] == 1.0

    def test_compare_models(self):
        evaluator = ModelEvaluator()
        evals = {
            "model_a": {"accuracy": 0.85, "f1_score": 0.83},
            "model_b": {"accuracy": 0.90, "f1_score": 0.88},
        }
        comparison = evaluator.compare_models(evals, primary_metric="accuracy")
        assert comparison["best_model"] == "model_b"
