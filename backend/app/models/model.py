"""Registered model and model version ORM models."""
from datetime import datetime
from typing import List, Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RegisteredModel(Base):
    """A registered model in the registry. Contains multiple versions."""

    __tablename__ = "registered_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    metadata_: Mapped[dict] = mapped_column("metadata_", JSONB, default=dict)
    framework: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    task_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    input_schema: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    output_schema: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    owner: Mapped[Optional["User"]] = relationship(  # type: ignore[name-defined]
        "User", back_populates="models"
    )
    versions: Mapped[List["ModelVersion"]] = relationship(
        "ModelVersion", back_populates="model", cascade="all, delete-orphan",
        order_by="ModelVersion.created_at.desc()"
    )

    @property
    def latest_version(self) -> Optional["ModelVersion"]:
        """Return the most recently created version, or None."""
        return self.versions[0] if self.versions else None

    @property
    def production_version(self) -> Optional["ModelVersion"]:
        """Return the current production version, or None."""
        for v in self.versions:
            if v.stage == "production":
                return v
        return None

    @property
    def version_count(self) -> int:
        return len(self.versions)

    def __repr__(self) -> str:
        return f"<RegisteredModel(id={self.id}, name={self.name})>"


class ModelVersion(Base):
    """A specific version of a registered model with artifact reference."""

    __tablename__ = "model_versions"
    __table_args__ = (
        UniqueConstraint("model_id", "version", name="uq_model_version"),
    )

    # Valid stage transitions
    VALID_STAGES = {"development", "staging", "production", "archived"}
    STAGE_TRANSITIONS = {
        "development": {"staging", "archived"},
        "staging": {"production", "development", "archived"},
        "production": {"staging", "archived"},
        "archived": {"development"},
    }

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("registered_models.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[str] = mapped_column(String(50), nullable=False)
    stage: Mapped[str] = mapped_column(String(20), default="development", nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    artifact_uri: Mapped[str] = mapped_column(String(1024), nullable=False)
    artifact_size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    framework: Mapped[str] = mapped_column(String(50), nullable=False)
    framework_version: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    runtime_dependencies: Mapped[dict] = mapped_column(JSONB, default=dict)
    input_schema: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    output_schema: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict)
    params: Mapped[dict] = mapped_column(JSONB, default=dict)
    tags: Mapped[list] = mapped_column(JSONB, default=list)
    run_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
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
    model: Mapped["RegisteredModel"] = relationship("RegisteredModel", back_populates="versions")

    def can_transition_to(self, new_stage: str) -> bool:
        """Check if transitioning to the given stage is valid."""
        if new_stage not in self.VALID_STAGES:
            return False
        return new_stage in self.STAGE_TRANSITIONS.get(self.stage, set())

    def __repr__(self) -> str:
        return f"<ModelVersion(id={self.id}, model_id={self.model_id}, version={self.version}, stage={self.stage})>"
