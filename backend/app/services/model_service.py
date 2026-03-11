"""Model registry service: CRUD for models and versions, artifact management."""
from typing import List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.models.model import RegisteredModel, ModelVersion
from app.registry.metadata import MetadataExtractor
from app.registry.model_store import get_model_store
from app.registry.version_manager import VersionManager
from app.schemas.model import ModelCreate, ModelUpdate, VersionCreate


class ModelService:
    """Service for managing registered models and their versions."""

    def __init__(self):
        self._version_manager = VersionManager()

    async def create_model(
        self, db: AsyncSession, data: ModelCreate, owner_id: int
    ) -> RegisteredModel:
        """Register a new model in the registry."""
        model = RegisteredModel(
            name=data.name,
            description=data.description,
            owner_id=owner_id,
            tags=data.tags,
            framework=data.framework,
            task_type=data.task_type,
            input_schema=data.input_schema,
            output_schema=data.output_schema,
        )
        db.add(model)
        await db.flush()
        await db.refresh(model)
        return model

    async def get_model(self, db: AsyncSession, model_id: int) -> RegisteredModel:
        """Get a model by ID with its versions loaded."""
        result = await db.execute(
            select(RegisteredModel)
            .options(selectinload(RegisteredModel.versions))
            .where(RegisteredModel.id == model_id)
        )
        model = result.scalar_one_or_none()
        if model is None:
            raise NotFoundError(f"Model {model_id} not found")
        return model

    async def get_model_by_name(self, db: AsyncSession, name: str) -> RegisteredModel:
        """Get a model by name."""
        result = await db.execute(
            select(RegisteredModel)
            .options(selectinload(RegisteredModel.versions))
            .where(RegisteredModel.name == name)
        )
        model = result.scalar_one_or_none()
        if model is None:
            raise NotFoundError(f"Model '{name}' not found")
        return model

    async def list_models(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        framework: Optional[str] = None,
        search: Optional[str] = None,
    ) -> Tuple[List[RegisteredModel], int]:
        """List models with pagination and optional filtering."""
        query = select(RegisteredModel).options(selectinload(RegisteredModel.versions))

        if framework:
            query = query.where(RegisteredModel.framework == framework)
        if search:
            query = query.where(RegisteredModel.name.ilike(f"%{search}%"))

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        # Paginate
        query = query.order_by(RegisteredModel.updated_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await db.execute(query)
        return list(result.scalars().all()), total

    async def update_model(
        self, db: AsyncSession, model_id: int, data: ModelUpdate
    ) -> RegisteredModel:
        """Update model metadata."""
        model = await self.get_model(db, model_id)

        if data.description is not None:
            model.description = data.description
        if data.tags is not None:
            model.tags = data.tags
        if data.task_type is not None:
            model.task_type = data.task_type
        if data.input_schema is not None:
            model.input_schema = data.input_schema
        if data.output_schema is not None:
            model.output_schema = data.output_schema

        await db.flush()
        await db.refresh(model)
        return model

    async def delete_model(self, db: AsyncSession, model_id: int) -> None:
        """Delete a model and all its versions/artifacts."""
        model = await self.get_model(db, model_id)

        # Delete artifacts from S3
        store = get_model_store()
        for version in model.versions:
            try:
                store.delete_version_artifacts(model.name, version.version)
            except Exception:
                pass

        await db.delete(model)
        await db.flush()

    async def create_version(
        self,
        db: AsyncSession,
        model_id: int,
        data: VersionCreate,
        artifact_data: bytes,
        user_id: int,
    ) -> ModelVersion:
        """Create a new model version with artifact upload.

        Args:
            db: Database session.
            model_id: Parent model ID.
            data: Version metadata.
            artifact_data: Raw model artifact bytes.
            user_id: Creating user.

        Returns:
            Created ModelVersion.
        """
        model = await self.get_model(db, model_id)

        # Ensure version is unique
        await self._version_manager.validate_version_unique(db, model_id, data.version)

        # Upload artifact
        store = get_model_store()
        filename = f"model.{data.framework}"
        artifact_uri, checksum, size_bytes = store.upload_artifact(
            model.name, data.version, filename, artifact_data
        )

        # Extract metadata if possible
        extracted = MetadataExtractor.extract(artifact_data, filename, data.framework)

        version = ModelVersion(
            model_id=model_id,
            version=data.version,
            stage="development",
            description=data.description,
            artifact_uri=artifact_uri,
            artifact_size_bytes=size_bytes,
            checksum_sha256=checksum,
            framework=data.framework,
            framework_version=data.framework_version,
            runtime_dependencies=data.runtime_dependencies or MetadataExtractor.extract_runtime_dependencies(data.framework),
            input_schema=data.input_schema or extracted.get("input_schema"),
            output_schema=data.output_schema or extracted.get("output_schema"),
            metrics=data.metrics,
            params=data.params,
            tags=data.tags,
            run_id=data.run_id,
            created_by=user_id,
        )
        db.add(version)
        await db.flush()
        await db.refresh(version)
        return version

    async def get_version(
        self, db: AsyncSession, model_id: int, version_id: int
    ) -> ModelVersion:
        """Get a specific model version."""
        result = await db.execute(
            select(ModelVersion).where(
                ModelVersion.id == version_id,
                ModelVersion.model_id == model_id,
            )
        )
        version = result.scalar_one_or_none()
        if version is None:
            raise NotFoundError(f"Version {version_id} not found for model {model_id}")
        return version

    async def transition_stage(
        self, db: AsyncSession, version_id: int, new_stage: str
    ) -> ModelVersion:
        """Transition a model version to a new stage."""
        return await self._version_manager.transition_stage(db, version_id, new_stage)

    async def get_next_version(
        self, db: AsyncSession, model_id: int, bump_type: str = "patch"
    ) -> str:
        """Get the next auto-generated version string."""
        return await self._version_manager.get_next_version(db, model_id, bump_type)
