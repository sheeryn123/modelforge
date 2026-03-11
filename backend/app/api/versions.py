"""Model version API: create versions, upload artifacts, manage stages."""
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.model import (
    StageTransitionRequest,
    VersionCreate,
    VersionListResponse,
    VersionResponse,
)
from app.services.model_service import ModelService

router = APIRouter()
model_service = ModelService()


@router.post("/{model_id}/versions", response_model=VersionResponse, status_code=201)
async def create_version(
    model_id: int,
    version: str = Form(...),
    framework: str = Form(...),
    description: str = Form(None),
    framework_version: str = Form(None),
    artifact: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a model artifact and create a new version."""
    artifact_data = await artifact.read()

    data = VersionCreate(
        version=version,
        framework=framework,
        description=description,
        framework_version=framework_version,
    )

    version_obj = await model_service.create_version(
        db, model_id, data, artifact_data, user.id
    )
    return version_obj


@router.get("/{model_id}/versions", response_model=VersionListResponse)
async def list_versions(
    model_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all versions of a model."""
    model = await model_service.get_model(db, model_id)
    return VersionListResponse(
        items=[VersionResponse.model_validate(v) for v in model.versions],
        total=len(model.versions),
    )


@router.get("/{model_id}/versions/{version_id}", response_model=VersionResponse)
async def get_version(
    model_id: int,
    version_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific model version."""
    version = await model_service.get_version(db, model_id, version_id)
    return version


@router.post("/{model_id}/versions/{version_id}/stage", response_model=VersionResponse)
async def transition_stage(
    model_id: int,
    version_id: int,
    data: StageTransitionRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Transition a model version to a new stage."""
    version = await model_service.transition_stage(db, version_id, data.new_stage)
    return version


@router.get("/{model_id}/next-version")
async def get_next_version(
    model_id: int,
    bump_type: str = "patch",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the next auto-generated version string."""
    next_ver = await model_service.get_next_version(db, model_id, bump_type)
    return {"next_version": next_ver}
