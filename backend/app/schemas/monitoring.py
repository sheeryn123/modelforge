"""Monitoring, drift detection, and alerting schemas."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class DriftReportRequest(BaseModel):
    """Request to compute drift between reference and current distributions."""
    deployment_id: int
    reference_window_hours: int = Field(default=168, ge=1, description="Reference window in hours (default 7 days)")
    current_window_hours: int = Field(default=24, ge=1, description="Current window in hours (default 1 day)")
    features: Optional[List[str]] = Field(None, description="Specific features to check (None = all)")


class FeatureDrift(BaseModel):
    """Drift metrics for a single feature."""
    feature_name: str
    psi: float = Field(description="Population Stability Index")
    kl_divergence: float = Field(description="KL divergence")
    ks_statistic: float = Field(description="Kolmogorov-Smirnov statistic")
    ks_p_value: float = Field(description="KS test p-value")
    chi_square_statistic: Optional[float] = Field(None, description="Chi-square statistic (categorical)")
    chi_square_p_value: Optional[float] = Field(None, description="Chi-square p-value")
    drift_detected: bool
    severity: str = Field(description="none, low, medium, high")


class DriftReport(BaseModel):
    """Complete drift report for a deployment."""
    deployment_id: int
    computed_at: datetime
    reference_window_hours: int
    current_window_hours: int
    overall_drift_score: float
    drift_detected: bool
    features: List[FeatureDrift]
    summary: str


class PerformanceMetrics(BaseModel):
    """Performance tracking metrics over a time window."""
    deployment_id: int
    window_start: datetime
    window_end: datetime
    total_requests: int
    error_count: int
    error_rate: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    latency_mean_ms: float
    throughput_rps: float
    accuracy: Optional[float] = None
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None


class PerformanceTimeline(BaseModel):
    """Performance metrics over multiple time windows."""
    deployment_id: int
    windows: List[PerformanceMetrics]
    trend: Dict[str, str] = Field(default_factory=dict, description="Trend direction per metric")


class AlertRuleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    deployment_id: int
    metric_type: str
    condition: str
    threshold: float
    window_minutes: int = Field(default=60, ge=1)
    cooldown_minutes: int = Field(default=30, ge=0)
    severity: str = "warning"
    notification_channels: List[str] = Field(default_factory=list)

    @field_validator("condition")
    @classmethod
    def validate_condition(cls, v: str) -> str:
        valid = {"gt", "gte", "lt", "lte", "eq"}
        if v not in valid:
            raise ValueError(f"Condition must be one of: {', '.join(valid)}")
        return v

    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v: str) -> str:
        valid = {"info", "warning", "critical"}
        if v not in valid:
            raise ValueError(f"Severity must be one of: {', '.join(valid)}")
        return v


class AlertRuleResponse(BaseModel):
    id: int
    name: str
    deployment_id: int
    metric_type: str
    condition: str
    threshold: float
    window_minutes: int
    cooldown_minutes: int
    severity: str
    is_active: bool
    notification_channels: List[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertResponse(BaseModel):
    id: int
    rule_id: int
    deployment_id: int
    severity: str
    message: str
    metric_value: Optional[float]
    threshold_value: Optional[float]
    status: str
    acknowledged_by: Optional[int]
    acknowledged_at: Optional[datetime]
    resolved_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class AlertListResponse(BaseModel):
    items: List[AlertResponse]
    total: int
    page: int
    page_size: int


class AlertAcknowledge(BaseModel):
    """Acknowledge or resolve an alert."""
    action: str = Field(..., description="acknowledge or resolve")

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in {"acknowledge", "resolve"}:
            raise ValueError("Action must be 'acknowledge' or 'resolve'")
        return v
