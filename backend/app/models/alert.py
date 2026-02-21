"""Alert and alert rule ORM models."""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AlertRule(Base):
    """Defines a threshold-based alert rule for a deployment."""

    __tablename__ = "alert_rules"

    METRIC_TYPES = {
        "drift_psi", "drift_kl", "drift_ks",
        "accuracy_drop", "precision_drop", "recall_drop", "f1_drop",
        "latency_p50", "latency_p95", "latency_p99",
        "error_rate", "throughput_drop",
    }
    CONDITIONS = {"gt", "gte", "lt", "lte", "eq"}
    SEVERITIES = {"info", "warning", "critical"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    deployment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deployments.id", ondelete="CASCADE"), nullable=False
    )
    metric_type: Mapped[str] = mapped_column(String(50), nullable=False)
    condition: Mapped[str] = mapped_column(String(20), nullable=False)
    threshold: Mapped[float] = mapped_column(Float, nullable=False)
    window_minutes: Mapped[int] = mapped_column(Integer, default=60)
    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=30)
    severity: Mapped[str] = mapped_column(String(20), default="warning")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notification_channels: Mapped[list] = mapped_column(JSONB, default=list)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    alerts: Mapped[list["Alert"]] = relationship(
        "Alert", back_populates="rule", cascade="all, delete-orphan"
    )

    def evaluate(self, metric_value: float) -> bool:
        """Evaluate whether the metric value triggers this rule."""
        if self.condition == "gt":
            return metric_value > self.threshold
        elif self.condition == "gte":
            return metric_value >= self.threshold
        elif self.condition == "lt":
            return metric_value < self.threshold
        elif self.condition == "lte":
            return metric_value <= self.threshold
        elif self.condition == "eq":
            return abs(metric_value - self.threshold) < 1e-9
        return False

    def __repr__(self) -> str:
        return f"<AlertRule(id={self.id}, name={self.name}, metric={self.metric_type})>"


class Alert(Base):
    """A fired alert instance."""

    __tablename__ = "alerts"

    STATUSES = {"open", "acknowledged", "resolved", "suppressed"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("alert_rules.id", ondelete="CASCADE"), nullable=False
    )
    deployment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deployments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metric_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    threshold_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open", nullable=False, index=True)
    acknowledged_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=True
    )
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    rule: Mapped["AlertRule"] = relationship("AlertRule", back_populates="alerts")

    def __repr__(self) -> str:
        return f"<Alert(id={self.id}, severity={self.severity}, status={self.status})>"
