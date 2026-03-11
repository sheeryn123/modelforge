"""Deployment management API."""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.deployment import (
    DeploymentCreate,
    DeploymentListResponse,
    DeploymentResponse,
    DeploymentUpdate,
)
from app.services.deployment_service import DeploymentService

router = APIRouter()
deployment_service = DeploymentService()


@router.post("", response_model=DeploymentResponse, status_code=201)
async def create_deployment(
    data: DeploymentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    deployment = await deployment_service.create_deployment(db, data, user.id)
    return deployment


@router.get("", response_model=DeploymentListResponse)
async def list_deployments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    deployments, total = await deployment_service.list_deployments(db, page, page_size, status)
    return DeploymentListResponse(
        items=[DeploymentResponse.model_validate(d) for d in deployments],
        total=total, page=page, page_size=page_size,
    )


@router.get("/{deployment_id}", response_model=DeploymentResponse)
async def get_deployment(
    deployment_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await deployment_service.get_deployment(db, deployment_id)


@router.patch("/{deployment_id}", response_model=DeploymentResponse)
async def update_deployment(
    deployment_id: int,
    data: DeploymentUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await deployment_service.update_deployment(db, deployment_id, data)


@router.post("/{deployment_id}/activate", response_model=DeploymentResponse)
async def activate_deployment(
    deployment_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await deployment_service.activate_deployment(db, deployment_id)


@router.delete("/{deployment_id}", status_code=204)
async def delete_deployment(
    deployment_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await deployment_service.delete_deployment(db, deployment_id)
