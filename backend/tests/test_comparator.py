"""Tests for run comparison: metric analysis, Pareto frontier, correlation."""
import numpy as np
import pytest
from app.experiments.comparator import RunComparator


class TestRunComparator:
    def test_build_metric_comparison(self):
        comparator = RunComparator()
        metrics_by_run = {
            1: {"accuracy": [0.8, 0.85, 0.9], "loss": [0.5, 0.3, 0.1]},
            2: {"accuracy": [0.7, 0.75, 0.8], "loss": [0.6, 0.4, 0.2]},
        }
        result = comparator._build_metric_comparison(metrics_by_run, [1, 2])

        assert "accuracy" in result
        assert "loss" in result
        assert result["accuracy"]["summary"]["best_run_id"] == 1  # Higher is better
        assert result["loss"]["summary"]["best_run_id"] == 1      # Lower is better

    def test_pareto_frontier(self):
        comparator = RunComparator()
        # Points: (accuracy, throughput)
        points = [(0.9, 100), (0.85, 200), (0.95, 50), (0.7, 300)]
        run_ids = [1, 2, 3, 4]

        frontier = comparator.compute_pareto_frontier(
            points, run_ids, maximize_x=True, maximize_y=True
        )
        # Run 3 (best accuracy) and Run 4 (best throughput) and Run 2 are on frontier
        assert 3 in frontier  # Highest accuracy
        assert 4 in frontier  # Highest throughput

    def test_hyperparameter_correlation(self):
        comparator = RunComparator()
        # Perfect positive correlation
        params = [1.0, 2.0, 3.0, 4.0, 5.0]
        metrics = [10.0, 20.0, 30.0, 40.0, 50.0]

        result = comparator.compute_hyperparameter_correlation(params, metrics)
        assert abs(result["pearson_r"] - 1.0) < 0.001
        assert result["pearson_p"] < 0.05

    def test_correlation_insufficient_data(self):
        comparator = RunComparator()
        result = comparator.compute_hyperparameter_correlation([1.0], [2.0])
        assert result["pearson_r"] == 0.0

    def test_find_best_run(self):
        comparator = RunComparator()
        metric_comparison = {
            "accuracy": {"summary": {"best_run_id": 1}},
            "f1": {"summary": {"best_run_id": 1}},
            "loss": {"summary": {"best_run_id": 2}},
        }
        best = comparator._find_best_run(metric_comparison, [1, 2])
        assert best["run_id"] == 1
        assert best["wins"] == 2
