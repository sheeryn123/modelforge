"""Deployment and inference log ORM models."""
from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Deployment(Base):
    """A deployed model version serving predictions."""

    __tablename__ = "deployments"

    VALID_STATUSES = {"pending", "deploying", "active", "failed", "stopped", "draining"}
    DEPLOYMENT_TYPES = {"realtime", "batch", "shadow", "ab_test"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    model_version_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    deployment_type: Mapped[str] = mapped_column(String(30), default="realtime", nullable=False)
    endpoint_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    replicas: Mapped[int] = mapped_column(Integer, default=1)
    min_replicas: Mapped[int] = mapped_column(Integer, default=1)
    max_replicas: Mapped[int] = mapped_column(Integer, default=5)
    cpu_limit: Mapped[str] = mapped_column(String(20), default="1000m")
    memory_limit: Mapped[str] = mapped_column(String(20), default="2Gi")
    gpu_count: Mapped[int] = mapped_column(Integer, default=0)
    shadow_model_version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("model_versions.id"), nullable=True
    )
    traffic_split: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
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
    model_version: Mapped["ModelVersion"] = relationship(  # type: ignore[name-defined]
        "ModelVersion", foreign_keys=[model_version_id]
    )
    shadow_model_version: Mapped[Optional["ModelVersion"]] = relationship(  # type: ignore[name-defined]
        "ModelVersion", foreign_keys=[shadow_model_version_id]
    )

    @property
    def is_active(self) -> bool:
        return self.status == "active"

    def __repr__(self) -> str:
        return f"<Deployment(id={self.id}, name={self.name}, status={self.status})>"


class InferenceLog(Base):
    """Log entry for a single inference request."""

    __tablename__ = "inference_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deployment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("deployments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_version_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("model_versions.id"), nullable=False
    )
    request_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    input_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    output_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    ground_truth: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_: Mapped[dict] = mapped_column("metadata_", JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    def __repr__(self) -> str:
        return f"<InferenceLog(id={self.id}, request_id={self.request_id})>"
