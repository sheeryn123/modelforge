"""Semantic versioning and stage transition management for model versions.

Handles version number generation, comparison, and enforcing valid
stage transitions (development -> staging -> production -> archived).
"""
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

import structlog
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, StageTransitionError
from app.models.model import ModelVersion, RegisteredModel

logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class SemanticVersion:
    """Parsed semantic version (major.minor.patch)."""
    major: int
    minor: int
    patch: int

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"

    def __lt__(self, other: "SemanticVersion") -> bool:
        return (self.major, self.minor, self.patch) < (other.major, other.minor, other.patch)

    def __le__(self, other: "SemanticVersion") -> bool:
        return (self.major, self.minor, self.patch) <= (other.major, other.minor, other.patch)

    def bump_major(self) -> "SemanticVersion":
        return SemanticVersion(self.major + 1, 0, 0)

    def bump_minor(self) -> "SemanticVersion":
        return SemanticVersion(self.major, self.minor + 1, 0)

    def bump_patch(self) -> "SemanticVersion":
        return SemanticVersion(self.major, self.minor, self.patch + 1)


SEMVER_PATTERN = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def parse_version(version_str: str) -> Optional[SemanticVersion]:
    """Parse a version string into a SemanticVersion, or None if not semver."""
    match = SEMVER_PATTERN.match(version_str)
    if match:
        return SemanticVersion(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    return None


def compare_versions(a: str, b: str) -> int:
    """Compare two version strings.

    Returns:
        -1 if a < b, 0 if equal, 1 if a > b.
        Falls back to lexicographic comparison for non-semver strings.
    """
    sv_a = parse_version(a)
    sv_b = parse_version(b)

    if sv_a and sv_b:
        if sv_a < sv_b:
            return -1
        elif sv_a == sv_b:
            return 0
        return 1

    # Lexicographic fallback
    if a < b:
        return -1
    elif a == b:
        return 0
    return 1


class VersionManager:
    """Manages model version lifecycle: creation, numbering, and stage transitions."""

    # Valid stage transitions (from -> set of allowed targets)
    STAGE_GRAPH = {
        "development": {"staging", "archived"},
        "staging": {"production", "development", "archived"},
        "production": {"staging", "archived"},
        "archived": {"development"},
    }

    async def get_next_version(
        self, db: AsyncSession, model_id: int, bump_type: str = "patch"
    ) -> str:
        """Compute the next semantic version for a model.

        Args:
            db: Database session.
            model_id: The registered model ID.
            bump_type: One of "major", "minor", "patch".

        Returns:
            Next version string (e.g., "1.0.1").
        """
        result = await db.execute(
            select(ModelVersion.version)
            .where(ModelVersion.model_id == model_id)
            .order_by(ModelVersion.created_at.desc())
        )
        versions = [row[0] for row in result.all()]

        if not versions:
            return "1.0.0"

        # Find the highest semantic version
        semvers = []
        for v in versions:
            sv = parse_version(v)
            if sv:
                semvers.append(sv)

        if not semvers:
            return "1.0.0"

        latest = max(semvers)

        if bump_type == "major":
            return str(latest.bump_major())
        elif bump_type == "minor":
            return str(latest.bump_minor())
        else:
            return str(latest.bump_patch())

    async def validate_version_unique(
        self, db: AsyncSession, model_id: int, version: str
    ) -> None:
        """Ensure the version string is not already used for this model.

        Raises:
            ConflictError: If the version already exists.
        """
        result = await db.execute(
            select(func.count()).where(
                ModelVersion.model_id == model_id,
                ModelVersion.version == version,
            )
        )
        if result.scalar() > 0:
            raise ConflictError(
                f"Version '{version}' already exists for model {model_id}",
                details={"model_id": model_id, "version": version},
            )

    async def transition_stage(
        self,
        db: AsyncSession,
        version_id: int,
        new_stage: str,
        demote_existing_production: bool = True,
    ) -> ModelVersion:
        """Transition a model version to a new stage.

        When promoting to ``production``, any existing production version of the
        same model is automatically demoted to ``staging`` (unless disabled).

        Args:
            db: Database session.
            version_id: ModelVersion ID to transition.
            new_stage: Target stage.
            demote_existing_production: Auto-demote the current production version.

        Returns:
            The updated ModelVersion.

        Raises:
            NotFoundError: Version not found.
            StageTransitionError: Invalid transition.
        """
        result = await db.execute(
            select(ModelVersion).where(ModelVersion.id == version_id)
        )
        version = result.scalar_one_or_none()
        if version is None:
            raise NotFoundError(f"Model version {version_id} not found")

        current_stage = version.stage
        allowed = self.STAGE_GRAPH.get(current_stage, set())

        if new_stage not in allowed:
            raise StageTransitionError(
                f"Cannot transition from '{current_stage}' to '{new_stage}'",
                details={
                    "current_stage": current_stage,
                    "new_stage": new_stage,
                    "allowed_transitions": list(allowed),
                },
            )

        # If promoting to production, demote any existing production version
        if new_stage == "production" and demote_existing_production:
            existing_prod = await db.execute(
                select(ModelVersion).where(
                    ModelVersion.model_id == version.model_id,
                    ModelVersion.stage == "production",
                    ModelVersion.id != version_id,
                )
            )
            for prod_version in existing_prod.scalars().all():
                logger.info(
                    "Demoting existing production version",
                    version_id=prod_version.id,
                    version=prod_version.version,
                )
                prod_version.stage = "staging"

        version.stage = new_stage
        await db.flush()
        await db.refresh(version)

        logger.info(
            "Stage transition completed",
            version_id=version_id,
            from_stage=current_stage,
            to_stage=new_stage,
        )
        return version

    async def get_versions_by_stage(
        self, db: AsyncSession, model_id: int, stage: str
    ) -> List[ModelVersion]:
        """Get all versions of a model in a given stage."""
        result = await db.execute(
            select(ModelVersion)
            .where(ModelVersion.model_id == model_id, ModelVersion.stage == stage)
            .order_by(ModelVersion.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_latest_version(
        self, db: AsyncSession, model_id: int, stage: Optional[str] = None
    ) -> Optional[ModelVersion]:
        """Get the latest version, optionally filtered by stage."""
        query = select(ModelVersion).where(ModelVersion.model_id == model_id)
        if stage:
            query = query.where(ModelVersion.stage == stage)
        query = query.order_by(ModelVersion.created_at.desc()).limit(1)

        result = await db.execute(query)
        return result.scalar_one_or_none()

    def sort_versions(self, versions: List[str]) -> List[str]:
        """Sort version strings, semantic versions first then lexicographic."""
        semver_list: List[Tuple[SemanticVersion, str]] = []
        other_list: List[str] = []

        for v in versions:
            sv = parse_version(v)
            if sv:
                semver_list.append((sv, v))
            else:
                other_list.append(v)

        semver_list.sort(key=lambda x: x[0])
        sorted_semver = [v for _, v in semver_list]
        other_list.sort()

        return sorted_semver + other_list
