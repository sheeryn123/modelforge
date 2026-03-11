"""Deployment service: deploy models, manage lifecycle, run inference."""
from typing import Any, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models.deployment import Deployment, InferenceLog
from app.models.model import ModelVersion
from app.schemas.deployment import DeploymentCreate, DeploymentUpdate


class DeploymentService:
    """Manages model deployment lifecycle."""

    async def create_deployment(
        self, db: AsyncSession, data: DeploymentCreate, user_id: int
    ) -> Deployment:
        """Create a new deployment."""
        # Verify model version exists
        result = await db.execute(
            select(ModelVersion).where(ModelVersion.id == data.model_version_id)
        )
        if result.scalar_one_or_none() is None:
            raise NotFoundError(f"Model version {data.model_version_id} not found")

        deployment = Deployment(
            name=data.name,
            model_version_id=data.model_version_id,
            status="pending",
            deployment_type=data.deployment_type,
            endpoint_url=f"/api/{settings.API_VERSION}/inference/{data.name}/predict",
            config=data.config,
            replicas=data.replicas,
            min_replicas=data.min_replicas,
            max_replicas=data.max_replicas,
            cpu_limit=data.cpu_limit,
            memory_limit=data.memory_limit,
            gpu_count=data.gpu_count,
            shadow_model_version_id=data.shadow_model_version_id,
            traffic_split=data.traffic_split,
            created_by=user_id,
        )
        db.add(deployment)
        await db.flush()
        await db.refresh(deployment)
        return deployment

    async def get_deployment(self, db: AsyncSession, deployment_id: int) -> Deployment:
        result = await db.execute(
            select(Deployment).where(Deployment.id == deployment_id)
        )
        deployment = result.scalar_one_or_none()
        if deployment is None:
            raise NotFoundError(f"Deployment {deployment_id} not found")
        return deployment

    async def get_deployment_by_name(self, db: AsyncSession, name: str) -> Deployment:
        result = await db.execute(
            select(Deployment).where(Deployment.name == name)
        )
        deployment = result.scalar_one_or_none()
        if deployment is None:
            raise NotFoundError(f"Deployment '{name}' not found")
        return deployment

    async def list_deployments(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> Tuple[List[Deployment], int]:
        query = select(Deployment)
        if status:
            query = query.where(Deployment.status == status)

        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        query = query.order_by(Deployment.updated_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    async def update_deployment(
        self, db: AsyncSession, deployment_id: int, data: DeploymentUpdate
    ) -> Deployment:
        deployment = await self.get_deployment(db, deployment_id)

        if data.status is not None:
            deployment.status = data.status
        if data.replicas is not None:
            deployment.replicas = data.replicas
        if data.config is not None:
            deployment.config = data.config
        if data.shadow_model_version_id is not None:
            deployment.shadow_model_version_id = data.shadow_model_version_id
        if data.traffic_split is not None:
            deployment.traffic_split = data.traffic_split

        await db.flush()
        await db.refresh(deployment)
        return deployment

    async def delete_deployment(self, db: AsyncSession, deployment_id: int) -> None:
        deployment = await self.get_deployment(db, deployment_id)
        await db.delete(deployment)
        await db.flush()

    async def activate_deployment(
        self, db: AsyncSession, deployment_id: int
    ) -> Deployment:
        deployment = await self.get_deployment(db, deployment_id)
        deployment.status = "active"
        await db.flush()
        await db.refresh(deployment)
        return deployment

    async def log_inference(
        self,
        db: AsyncSession,
        deployment_id: int,
        model_version_id: int,
        input_data: Optional[Dict] = None,
        output_data: Optional[Dict] = None,
        latency_ms: Optional[float] = None,
        status_code: int = 200,
        error_message: Optional[str] = None,
        metadata: Optional[Dict] = None,
    ) -> InferenceLog:
        """Log an inference request for monitoring."""
        log = InferenceLog(
            deployment_id=deployment_id,
            model_version_id=model_version_id,
            request_id=str(uuid.uuid4()),
            input_data=input_data,
            output_data=output_data,
            latency_ms=latency_ms,
            status_code=status_code,
            error_message=error_message,
            metadata_=metadata or {},
        )
        db.add(log)
        await db.flush()
        return log

    async def get_inference_logs(
        self,
        db: AsyncSession,
        deployment_id: int,
        page: int = 1,
        page_size: int = 50,
    ) -> Tuple[List[InferenceLog], int]:
        query = select(InferenceLog).where(
            InferenceLog.deployment_id == deployment_id
        )
        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        query = query.order_by(InferenceLog.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        return list(result.scalars().all()), total
