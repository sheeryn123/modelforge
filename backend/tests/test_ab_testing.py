"""Tests for A/B testing: traffic splitting, statistical analysis."""
import pytest
from app.evaluation.ab_testing import ABTest, ABTestManager, ABVariant


class TestABVariant:
    def test_initial_state(self):
        v = ABVariant(name="control", model_version_id=1, traffic_pct=0.5)
        assert v.total == 0
        assert v.success_rate == 0.0

    def test_record_outcomes(self):
        v = ABVariant(name="control", model_version_id=1, traffic_pct=0.5)
        v.record_outcome(True)
        v.record_outcome(True)
        v.record_outcome(False)
        assert v.total == 3
        assert v.successes == 2
        assert abs(v.success_rate - 2/3) < 0.001


class TestABTest:
    def _make_test(self):
        control = ABVariant(name="v1", model_version_id=1, traffic_pct=0.5)
        treatment = ABVariant(name="v2", model_version_id=2, traffic_pct=0.5)
        return ABTest(name="test1", control=control, treatment=treatment, min_sample_size=10)

    def test_routing(self):
        test = self._make_test()
        results = [test.route() for _ in range(1000)]
        control_count = results.count("v1")
        treatment_count = results.count("v2")
        # Should be roughly 50/50
        assert 350 < control_count < 650
        assert 350 < treatment_count < 650

    def test_has_enough_data(self):
        test = self._make_test()
        assert not test.has_enough_data()
        for _ in range(15):
            test.control.record_outcome(True)
            test.treatment.record_outcome(True)
        assert test.has_enough_data()

    def test_analyze_no_difference(self):
        test = self._make_test()
        # Both variants have ~50% success
        for _ in range(500):
            test.control.record_outcome(True)
            test.control.record_outcome(False)
            test.treatment.record_outcome(True)
            test.treatment.record_outcome(False)

        result = test.analyze()
        assert not result.is_significant
        assert abs(result.relative_improvement) < 5
        assert "NO_SIGNIFICANT" in result.recommendation

    def test_analyze_significant_difference(self):
        test = self._make_test()
        # Control: 50% success, Treatment: 70% success
        for _ in range(500):
            test.control.record_outcome(True)
            test.control.record_outcome(False)
        for _ in range(700):
            test.treatment.record_outcome(True)
        for _ in range(300):
            test.treatment.record_outcome(False)

        result = test.analyze()
        assert result.is_significant
        assert result.relative_improvement > 0
        assert "DEPLOY_TREATMENT" in result.recommendation

    def test_analyze_continuous(self):
        test = self._make_test()
        import random
        random.seed(42)
        for _ in range(200):
            test.control.record_outcome(True, value=random.gauss(100, 10))
            test.treatment.record_outcome(True, value=random.gauss(120, 10))

        result = test.analyze_continuous()
        assert result["treatment_mean"] > result["control_mean"]
        assert result["is_significant"]


class TestABTestManager:
    def test_create_and_retrieve(self):
        mgr = ABTestManager()
        test = mgr.create_test(
            "exp1", "baseline", 1, "challenger", 2, traffic_split=0.3
        )
        assert test.name == "exp1"
        assert test.treatment.traffic_pct == 0.3

        retrieved = mgr.get_test("exp1")
        assert retrieved.name == "exp1"

    def test_route_request(self):
        mgr = ABTestManager()
        mgr.create_test("exp1", "A", 1, "B", 2, traffic_split=0.5)
        variant = mgr.route_request("exp1")
        assert variant in ("A", "B")
