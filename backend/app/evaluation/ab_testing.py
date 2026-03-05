"""A/B testing framework for model comparison.

Implements traffic splitting, statistical significance testing (binomial test,
z-test for proportions), and confidence interval calculation for comparing
two model variants in production.
"""
import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from scipy import stats
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class ABVariant:
    """Represents one variant (model) in an A/B test."""
    name: str
    model_version_id: int
    traffic_pct: float
    successes: int = 0
    failures: int = 0
    total: int = 0
    values: List[float] = field(default_factory=list)

    @property
    def success_rate(self) -> float:
        if self.total == 0:
            return 0.0
        return self.successes / self.total

    @property
    def conversion_rate(self) -> float:
        return self.success_rate

    def record_outcome(self, success: bool, value: Optional[float] = None) -> None:
        """Record a single outcome for this variant."""
        self.total += 1
        if success:
            self.successes += 1
        else:
            self.failures += 1
        if value is not None:
            self.values.append(value)


@dataclass
class ABTestResult:
    """Statistical analysis result of an A/B test."""
    test_name: str
    control: Dict[str, Any]
    treatment: Dict[str, Any]
    z_statistic: float
    p_value: float
    confidence_level: float
    is_significant: bool
    effect_size: float
    relative_improvement: float
    confidence_interval: Tuple[float, float]
    power: float
    required_sample_size: int
    recommendation: str


class ABTestManager:
    """Manages A/B tests for model comparison."""

    def __init__(self):
        self._tests: Dict[str, "ABTest"] = {}

    def create_test(
        self,
        name: str,
        control_name: str,
        control_model_version_id: int,
        treatment_name: str,
        treatment_model_version_id: int,
        traffic_split: float = 0.5,
        confidence_level: float = 0.95,
        min_sample_size: int = 100,
    ) -> "ABTest":
        """Create a new A/B test.

        Args:
            name: Test name.
            control_name: Name for the control variant (baseline model).
            control_model_version_id: Model version ID for control.
            treatment_name: Name for the treatment variant (challenger model).
            treatment_model_version_id: Model version ID for treatment.
            traffic_split: Fraction of traffic to send to treatment (0-1).
            confidence_level: Required confidence for significance (e.g., 0.95).
            min_sample_size: Minimum samples before analysis is valid.

        Returns:
            Created ABTest instance.
        """
        control = ABVariant(
            name=control_name,
            model_version_id=control_model_version_id,
            traffic_pct=1 - traffic_split,
        )
        treatment = ABVariant(
            name=treatment_name,
            model_version_id=treatment_model_version_id,
            traffic_pct=traffic_split,
        )

        test = ABTest(
            name=name,
            control=control,
            treatment=treatment,
            confidence_level=confidence_level,
            min_sample_size=min_sample_size,
        )
        self._tests[name] = test
        return test

    def get_test(self, name: str) -> "ABTest":
        """Get an existing test by name."""
        if name not in self._tests:
            raise KeyError(f"A/B test '{name}' not found")
        return self._tests[name]

    def route_request(self, test_name: str) -> str:
        """Route an incoming request to a variant.

        Returns the variant name (control or treatment) based on traffic split.
        """
        test = self.get_test(test_name)
        return test.route()


class ABTest:
    """A single A/B test between two model variants."""

    def __init__(
        self,
        name: str,
        control: ABVariant,
        treatment: ABVariant,
        confidence_level: float = 0.95,
        min_sample_size: int = 100,
    ):
        self.name = name
        self.control = control
        self.treatment = treatment
        self.confidence_level = confidence_level
        self.min_sample_size = min_sample_size
        self.created_at = datetime.now(timezone.utc)
        self.is_active = True

    def route(self) -> str:
        """Route to control or treatment based on traffic split."""
        if random.random() < self.treatment.traffic_pct:
            return self.treatment.name
        return self.control.name

    def record_outcome(
        self,
        variant_name: str,
        success: bool,
        value: Optional[float] = None,
    ) -> None:
        """Record an outcome for a variant."""
        if variant_name == self.control.name:
            self.control.record_outcome(success, value)
        elif variant_name == self.treatment.name:
            self.treatment.record_outcome(success, value)
        else:
            raise ValueError(f"Unknown variant: {variant_name}")

    def has_enough_data(self) -> bool:
        """Check if both variants have enough samples for analysis."""
        return (
            self.control.total >= self.min_sample_size
            and self.treatment.total >= self.min_sample_size
        )

    def analyze(self) -> ABTestResult:
        """Perform statistical analysis of the A/B test.

        Uses a two-proportion z-test for binary outcomes.

        Returns:
            ABTestResult with statistical details and recommendation.
        """
        n_c = self.control.total
        n_t = self.treatment.total
        p_c = self.control.success_rate
        p_t = self.treatment.success_rate

        # Pooled proportion under H0
        p_pool = (self.control.successes + self.treatment.successes) / max(n_c + n_t, 1)

        # Standard error of the difference
        se = math.sqrt(max(p_pool * (1 - p_pool) * (1 / max(n_c, 1) + 1 / max(n_t, 1)), 1e-15))

        # Z-statistic
        z_stat = (p_t - p_c) / max(se, 1e-15)

        # Two-tailed p-value
        p_value = 2.0 * (1.0 - stats.norm.cdf(abs(z_stat)))

        alpha = 1 - self.confidence_level
        is_significant = p_value < alpha

        # Confidence interval for the difference (p_t - p_c)
        se_diff = math.sqrt(
            max(p_c * (1 - p_c) / max(n_c, 1) + p_t * (1 - p_t) / max(n_t, 1), 1e-15)
        )
        z_crit = stats.norm.ppf(1 - alpha / 2)
        ci_lower = (p_t - p_c) - z_crit * se_diff
        ci_upper = (p_t - p_c) + z_crit * se_diff

        # Effect size (Cohen's h)
        effect_size = 2 * (math.asin(math.sqrt(max(p_t, 0))) - math.asin(math.sqrt(max(p_c, 0))))

        # Relative improvement
        relative_improvement = (p_t - p_c) / max(p_c, 1e-10) * 100

        # Statistical power
        power = self._compute_power(p_c, p_t, n_c, n_t, alpha)

        # Required sample size for 80% power
        required_n = self._required_sample_size(p_c, effect_size=0.05, alpha=alpha, power=0.8)

        # Recommendation
        if not self.has_enough_data():
            recommendation = "INSUFFICIENT_DATA: Continue collecting data."
        elif is_significant and p_t > p_c:
            recommendation = f"DEPLOY_TREATMENT: {self.treatment.name} shows significant improvement ({relative_improvement:.1f}%)."
        elif is_significant and p_t < p_c:
            recommendation = f"KEEP_CONTROL: {self.control.name} is significantly better."
        else:
            recommendation = "NO_SIGNIFICANT_DIFFERENCE: Continue the test or accept the null hypothesis."

        return ABTestResult(
            test_name=self.name,
            control={
                "name": self.control.name,
                "total": n_c,
                "successes": self.control.successes,
                "success_rate": round(p_c, 6),
            },
            treatment={
                "name": self.treatment.name,
                "total": n_t,
                "successes": self.treatment.successes,
                "success_rate": round(p_t, 6),
            },
            z_statistic=round(z_stat, 4),
            p_value=round(p_value, 6),
            confidence_level=self.confidence_level,
            is_significant=is_significant,
            effect_size=round(effect_size, 4),
            relative_improvement=round(relative_improvement, 2),
            confidence_interval=(round(ci_lower, 6), round(ci_upper, 6)),
            power=round(power, 4),
            required_sample_size=required_n,
            recommendation=recommendation,
        )

    def analyze_continuous(self) -> Dict[str, Any]:
        """Analyze continuous-valued outcomes using a Welch's t-test.

        For cases where the metric is continuous (e.g., latency, revenue).
        """
        vals_c = np.array(self.control.values)
        vals_t = np.array(self.treatment.values)

        if len(vals_c) < 2 or len(vals_t) < 2:
            return {"error": "Insufficient data for continuous analysis"}

        mean_c, mean_t = float(np.mean(vals_c)), float(np.mean(vals_t))
        std_c, std_t = float(np.std(vals_c, ddof=1)), float(np.std(vals_t, ddof=1))

        # Welch's t-test
        t_stat, p_value = stats.ttest_ind(vals_c, vals_t, equal_var=False)

        alpha = 1 - self.confidence_level
        is_significant = p_value < alpha

        # Effect size (Cohen's d)
        pooled_std = math.sqrt((std_c ** 2 + std_t ** 2) / 2)
        cohens_d = (mean_t - mean_c) / max(pooled_std, 1e-10)

        return {
            "control_mean": round(mean_c, 6),
            "control_std": round(std_c, 6),
            "treatment_mean": round(mean_t, 6),
            "treatment_std": round(std_t, 6),
            "t_statistic": round(float(t_stat), 4),
            "p_value": round(float(p_value), 6),
            "is_significant": is_significant,
            "cohens_d": round(cohens_d, 4),
            "mean_difference": round(mean_t - mean_c, 6),
        }

    def _compute_power(
        self, p_c: float, p_t: float, n_c: int, n_t: int, alpha: float
    ) -> float:
        """Compute the statistical power of the current test."""
        if n_c == 0 or n_t == 0:
            return 0.0

        se = math.sqrt(max(p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t, 1e-15))
        z_crit = stats.norm.ppf(1 - alpha / 2)
        z_effect = abs(p_t - p_c) / max(se, 1e-15)

        # Power = P(reject H0 | H1 is true)
        power = 1 - stats.norm.cdf(z_crit - z_effect) + stats.norm.cdf(-z_crit - z_effect)
        return float(min(max(power, 0.0), 1.0))

    def _required_sample_size(
        self, baseline_rate: float, effect_size: float, alpha: float = 0.05, power: float = 0.8
    ) -> int:
        """Compute required sample size per group for a given effect size and power."""
        p1 = baseline_rate
        p2 = baseline_rate + effect_size

        if p1 <= 0 or p1 >= 1 or p2 <= 0 or p2 >= 1:
            return 0

        z_alpha = stats.norm.ppf(1 - alpha / 2)
        z_beta = stats.norm.ppf(power)

        p_bar = (p1 + p2) / 2
        n = ((z_alpha * math.sqrt(2 * p_bar * (1 - p_bar))
              + z_beta * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2) / max((p2 - p1) ** 2, 1e-15)

        return int(math.ceil(n))
