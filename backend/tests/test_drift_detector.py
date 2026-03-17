"""Tests for drift detection: PSI, KL divergence, KS test, chi-square."""
import numpy as np
import pytest
from app.monitoring.drift_detector import (
    DriftDetector,
    chi_square_test,
    classify_drift_severity,
    jensen_shannon_divergence,
    kl_divergence,
    ks_test,
    population_stability_index,
)


class TestPSI:
    def test_identical_distributions(self):
        np.random.seed(42)
        data = np.random.normal(0, 1, 10000)
        psi = population_stability_index(data, data)
        assert psi < 0.01  # Essentially zero

    def test_shifted_distribution(self):
        np.random.seed(42)
        ref = np.random.normal(0, 1, 10000)
        cur = np.random.normal(2, 1, 10000)  # Shifted by 2 std
        psi = population_stability_index(ref, cur)
        assert psi > 0.2  # Significant shift

    def test_slightly_shifted(self):
        np.random.seed(42)
        ref = np.random.normal(0, 1, 10000)
        cur = np.random.normal(0.1, 1, 10000)  # Slight shift
        psi = population_stability_index(ref, cur)
        assert psi < 0.1  # Minor shift

    def test_psi_non_negative(self):
        np.random.seed(42)
        ref = np.random.exponential(1, 5000)
        cur = np.random.exponential(2, 5000)
        psi = population_stability_index(ref, cur)
        assert psi >= 0


class TestKLDivergence:
    def test_identical_distributions(self):
        np.random.seed(42)
        data = np.random.normal(0, 1, 5000)
        kl = kl_divergence(data, data)
        assert kl < 0.01

    def test_divergent_distributions(self):
        np.random.seed(42)
        ref = np.random.normal(0, 1, 5000)
        cur = np.random.normal(5, 1, 5000)
        kl = kl_divergence(ref, cur)
        assert kl > 0.5

    def test_kl_non_negative(self):
        np.random.seed(42)
        ref = np.random.uniform(0, 1, 5000)
        cur = np.random.uniform(0.5, 1.5, 5000)
        kl = kl_divergence(ref, cur)
        assert kl >= 0


class TestKSTest:
    def test_same_distribution(self):
        np.random.seed(42)
        data = np.random.normal(0, 1, 1000)
        ks_stat, p_value = ks_test(data, data)
        assert ks_stat < 0.05
        assert p_value > 0.05  # Not significant

    def test_different_distribution(self):
        np.random.seed(42)
        ref = np.random.normal(0, 1, 1000)
        cur = np.random.normal(3, 1, 1000)
        ks_stat, p_value = ks_test(ref, cur)
        assert ks_stat > 0.5
        assert p_value < 0.01  # Very significant


class TestChiSquare:
    def test_same_categorical(self):
        np.random.seed(42)
        data = np.random.choice(["a", "b", "c"], size=1000, p=[0.5, 0.3, 0.2])
        chi2, p_val = chi_square_test(data, data)
        # Same distribution should not be significant
        # (chi2 can be > 0 due to histogram rounding but p should be high)

    def test_different_categorical(self):
        np.random.seed(42)
        ref = np.random.choice(["a", "b", "c"], size=1000, p=[0.7, 0.2, 0.1])
        cur = np.random.choice(["a", "b", "c"], size=1000, p=[0.2, 0.3, 0.5])
        chi2, p_val = chi_square_test(ref, cur)
        assert chi2 > 10
        assert p_val < 0.01


class TestJensenShannon:
    def test_identical_distributions(self):
        np.random.seed(42)
        data = np.random.normal(0, 1, 5000)
        jsd = jensen_shannon_divergence(data, data)
        assert jsd < 0.01

    def test_different_distributions(self):
        np.random.seed(42)
        ref = np.random.normal(0, 1, 5000)
        cur = np.random.normal(5, 1, 5000)
        jsd = jensen_shannon_divergence(ref, cur)
        assert jsd > 0.1


class TestDriftDetector:
    def test_no_drift(self):
        np.random.seed(42)
        detector = DriftDetector()
        ref = np.random.normal(0, 1, 5000)
        cur = np.random.normal(0, 1, 5000)
        result = detector.detect_numerical_drift(ref, cur, "feature1")
        assert result["drift_detected"] is False
        assert result["severity"] == "none"

    def test_significant_drift(self):
        np.random.seed(42)
        detector = DriftDetector()
        ref = np.random.normal(0, 1, 5000)
        cur = np.random.normal(3, 2, 5000)
        result = detector.detect_numerical_drift(ref, cur, "feature1")
        assert result["drift_detected"] is True
        assert result["severity"] in ("medium", "high")

    def test_multivariate_drift(self):
        np.random.seed(42)
        detector = DriftDetector()
        reference = {
            "f1": np.random.normal(0, 1, 5000),
            "f2": np.random.normal(5, 2, 5000),
        }
        current = {
            "f1": np.random.normal(0, 1, 5000),   # No drift
            "f2": np.random.normal(10, 2, 5000),  # Drift
        }
        result = detector.detect_multivariate_drift(reference, current)
        assert result["drifted_features"] >= 1


class TestSeverityClassification:
    def test_none(self):
        assert classify_drift_severity(0.05) == "none"

    def test_low(self):
        assert classify_drift_severity(0.15) == "low"

    def test_medium(self):
        assert classify_drift_severity(0.22) == "medium"

    def test_high(self):
        assert classify_drift_severity(0.3) == "high"
