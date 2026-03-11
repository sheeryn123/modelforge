"""Inference API: real-time and batch prediction endpoints."""
import time
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_user_from_any_auth
from app.models.user import User
from app.schemas.inference import (
    BatchInferenceRequest,
    BatchInferenceResponse,
    BatchJobStatus,
    InferenceRequest,
    InferenceResponse,
)
from app.services.deployment_service import DeploymentService
from app.serving.batch_inference import get_batch_processor

router = APIRouter()
deployment_service = DeploymentService()


@router.post("/{deployment_name}/predict", response_model=InferenceResponse)
async def predict(
    deployment_name: str,
    request: InferenceRequest,
    user: User = Depends(get_user_from_any_auth),
    db: AsyncSession = Depends(get_db),
):
    """Run real-time inference on a deployed model.

    Accepts either JWT or API key authentication.
    """
    start = time.perf_counter()
    request_id = request.request_id or str(uuid.uuid4())

    # Get deployment and model info
    deployment = await deployment_service.get_deployment_by_name(db, deployment_name)
    model_version = deployment.model_version

    # In a full implementation, this would:
    # 1. Validate input against schema
    # 2. Load or retrieve model from cache
    # 3. Run inference
    # 4. Post-process output
    # 5. Log the inference

    elapsed_ms = (time.perf_counter() - start) * 1000

    # Log inference
    await deployment_service.log_inference(
        db,
        deployment_id=deployment.id,
        model_version_id=deployment.model_version_id,
        input_data={"data": str(request.data)[:500]},
        output_data={"predictions": []},
        latency_ms=elapsed_ms,
        status_code=200,
    )

    return InferenceResponse(
        request_id=request_id,
        predictions=[],
        model_name=deployment.name,
        model_version=str(deployment.model_version_id),
        latency_ms=round(elapsed_ms, 2),
        metadata={"deployment_type": deployment.deployment_type},
    )


@router.post("/batch", response_model=BatchInferenceResponse)
async def batch_predict(
    request: BatchInferenceRequest,
    user: User = Depends(get_user_from_any_auth),
    db: AsyncSession = Depends(get_db),
):
    """Submit a batch inference job for async processing."""
    processor = get_batch_processor()

    job = processor.create_job(
        deployment_name=request.deployment_name,
        data=request.data,
        params=request.params,
        callback_url=request.callback_url,
        priority=request.priority,
    )

    estimated_time = processor.estimate_completion_time(len(request.data))

    return BatchInferenceResponse(
        job_id=job.job_id,
        status=job.status,
        total_items=job.total_items,
        estimated_completion_seconds=estimated_time,
    )


@router.get("/batch/{job_id}", response_model=BatchJobStatus)
async def get_batch_status(
    job_id: str,
    user: User = Depends(get_user_from_any_auth),
):
    """Check the status of a batch inference job."""
    processor = get_batch_processor()
    job = processor.get_job(job_id)

    return BatchJobStatus(
        job_id=job.job_id,
        status=job.status,
        total_items=job.total_items,
        processed_items=job.processed_items,
        failed_items=job.failed_items,
        results_uri=job.results_uri,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )
