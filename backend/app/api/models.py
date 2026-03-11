"""Model registry API: CRUD for registered models."""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.model import (
    ModelCreate,
    ModelListResponse,
    ModelResponse,
    ModelUpdate,
)
from app.services.model_service import ModelService

router = APIRouter()
model_service = ModelService()


@router.post("", response_model=ModelResponse, status_code=201)
async def create_model(
    data: ModelCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Register a new model in the registry."""
    model = await model_service.create_model(db, data, user.id)
    return ModelResponse(
        id=model.id,
        name=model.name,
        description=model.description,
        owner_id=model.owner_id,
        tags=model.tags,
        framework=model.framework,
        task_type=model.task_type,
        input_schema=model.input_schema,
        output_schema=model.output_schema,
        created_at=model.created_at,
        updated_at=model.updated_at,
        version_count=model.version_count,
    )


@router.get("", response_model=ModelListResponse)
async def list_models(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    framework: Optional[str] = None,
    search: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List registered models with filtering and pagination."""
    models, total = await model_service.list_models(db, page, page_size, framework, search)
    return ModelListResponse(
        items=[
            ModelResponse(
                id=m.id,
                name=m.name,
                description=m.description,
                owner_id=m.owner_id,
                tags=m.tags,
                framework=m.framework,
                task_type=m.task_type,
                input_schema=m.input_schema,
                output_schema=m.output_schema,
                created_at=m.created_at,
                updated_at=m.updated_at,
                version_count=m.version_count,
            )
            for m in models
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a registered model by ID."""
    model = await model_service.get_model(db, model_id)
    return ModelResponse(
        id=model.id,
        name=model.name,
        description=model.description,
        owner_id=model.owner_id,
        tags=model.tags,
        framework=model.framework,
        task_type=model.task_type,
        input_schema=model.input_schema,
        output_schema=model.output_schema,
        created_at=model.created_at,
        updated_at=model.updated_at,
        version_count=model.version_count,
    )


@router.patch("/{model_id}", response_model=ModelResponse)
async def update_model(
    model_id: int,
    data: ModelUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update model metadata."""
    model = await model_service.update_model(db, model_id, data)
    return ModelResponse(
        id=model.id,
        name=model.name,
        description=model.description,
        owner_id=model.owner_id,
        tags=model.tags,
        framework=model.framework,
        task_type=model.task_type,
        input_schema=model.input_schema,
        output_schema=model.output_schema,
        created_at=model.created_at,
        updated_at=model.updated_at,
        version_count=model.version_count,
    )


@router.delete("/{model_id}", status_code=204)
async def delete_model(
    model_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a registered model and all its versions."""
    await model_service.delete_model(db, model_id)
