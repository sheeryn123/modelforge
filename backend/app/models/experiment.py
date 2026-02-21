"""Experiment tracking ORM models: Experiment, Run, Metrics, Params, Artifacts."""
from datetime import datetime
from typing import List, Optional

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Experiment(Base):
    """A logical grouping of runs (e.g., one experiment per ML task)."""

    __tablename__ = "experiments"

    LIFECYCLE_STAGES = {"active", "deleted"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    artifact_location: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    lifecycle_stage: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    runs: Mapped[List["Run"]] = relationship(
        "Run", back_populates="experiment", cascade="all, delete-orphan",
        order_by="Run.start_time.desc()"
    )

    @property
    def run_count(self) -> int:
        return len(self.runs)

    def __repr__(self) -> str:
        return f"<Experiment(id={self.id}, name={self.name})>"


class Run(Base):
    """A single training/evaluation run within an experiment."""

    __tablename__ = "runs"

    VALID_STATUSES = {"running", "completed", "failed", "killed"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_uuid: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    experiment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("experiments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="running", nullable=False, index=True)
    start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    source_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    source_name: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    git_commit: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    system_info: Mapped[dict] = mapped_column(JSONB, default=dict)
    dataset_version_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    experiment: Mapped["Experiment"] = relationship("Experiment", back_populates="runs")
    metrics: Mapped[List["RunMetric"]] = relationship(
        "RunMetric", back_populates="run", cascade="all, delete-orphan"
    )
    params: Mapped[List["RunParam"]] = relationship(
        "RunParam", back_populates="run", cascade="all, delete-orphan"
    )
    artifacts: Mapped[List["RunArtifact"]] = relationship(
        "RunArtifact", back_populates="run", cascade="all, delete-orphan"
    )

    @property
    def duration_seconds(self) -> Optional[float]:
        if self.end_time and self.start_time:
            return (self.end_time - self.start_time).total_seconds()
        return None

    def __repr__(self) -> str:
        return f"<Run(id={self.id}, uuid={self.run_uuid}, status={self.status})>"


class RunMetric(Base):
    """A single metric data-point logged during a run (supports step-wise logging)."""

    __tablename__ = "run_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    step: Mapped[int] = mapped_column(Integer, default=0)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="metrics")

    def __repr__(self) -> str:
        return f"<RunMetric(run_id={self.run_id}, key={self.key}, value={self.value}, step={self.step})>"


class RunParam(Base):
    """A hyperparameter logged for a run (key-value, unique per run)."""

    __tablename__ = "run_params"
    __table_args__ = (
        UniqueConstraint("run_id", "key", name="uq_run_param"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[str] = mapped_column(String(1000), nullable=False)

    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="params")

    def __repr__(self) -> str:
        return f"<RunParam(run_id={self.run_id}, key={self.key}, value={self.value})>"


class RunArtifact(Base):
    """A file artifact associated with a run (model checkpoint, plot, etc.)."""

    __tablename__ = "run_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    artifact_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    artifact_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    checksum: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    run: Mapped["Run"] = relationship("Run", back_populates="artifacts")

    def __repr__(self) -> str:
        return f"<RunArtifact(run_id={self.run_id}, name={self.name})>"


class DatasetVersion(Base):
    """Versioned dataset with fingerprinting for reproducibility tracking."""

    __tablename__ = "dataset_versions"
    __table_args__ = (
        UniqueConstraint("name", "version", name="uq_dataset_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    column_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    schema_: Mapped[Optional[dict]] = mapped_column("schema_", JSONB, nullable=True)
    statistics: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    source_uri: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    parent_version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("dataset_versions.id"), nullable=True
    )
    diff_summary: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_by: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<DatasetVersion(name={self.name}, version={self.version})>"
