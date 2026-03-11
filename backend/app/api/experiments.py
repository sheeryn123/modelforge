"""Experiment and run tracking API."""
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.experiment import (
    ExperimentCreate,
    ExperimentListResponse,
    ExperimentResponse,
    ExperimentUpdate,
    MetricBatchLog,
    ParamBatchLog,
    RunComparisonRequest,
    RunComparisonResponse,
    RunCreate,
    RunListResponse,
    RunResponse,
    RunUpdate,
)
from app.services.experiment_service import ExperimentService

router = APIRouter()
experiment_service = ExperimentService()


@router.post("", response_model=ExperimentResponse, status_code=201)
async def create_experiment(
    data: ExperimentCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    exp = await experiment_service.create_experiment(db, data, user.id)
    return ExperimentResponse(
        id=exp.id, name=exp.name, description=exp.description,
        owner_id=exp.owner_id, tags=exp.tags, lifecycle_stage=exp.lifecycle_stage,
        created_at=exp.created_at, updated_at=exp.updated_at, run_count=0,
    )


@router.get("", response_model=ExperimentListResponse)
async def list_experiments(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    exps, total = await experiment_service.list_experiments(db, page, page_size, search)
    return ExperimentListResponse(
        items=[
            ExperimentResponse(
                id=e.id, name=e.name, description=e.description,
                owner_id=e.owner_id, tags=e.tags, lifecycle_stage=e.lifecycle_stage,
                created_at=e.created_at, updated_at=e.updated_at, run_count=e.run_count,
            )
            for e in exps
        ],
        total=total, page=page, page_size=page_size,
    )


@router.get("/{experiment_id}", response_model=ExperimentResponse)
async def get_experiment(
    experiment_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    exp = await experiment_service.get_experiment(db, experiment_id)
    return ExperimentResponse(
        id=exp.id, name=exp.name, description=exp.description,
        owner_id=exp.owner_id, tags=exp.tags, lifecycle_stage=exp.lifecycle_stage,
        created_at=exp.created_at, updated_at=exp.updated_at, run_count=exp.run_count,
    )


@router.patch("/{experiment_id}", response_model=ExperimentResponse)
async def update_experiment(
    experiment_id: int,
    data: ExperimentUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    exp = await experiment_service.update_experiment(db, experiment_id, data)
    return exp


@router.post("/{experiment_id}/runs", response_model=RunResponse, status_code=201)
async def start_run(
    experiment_id: int,
    data: RunCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    run = await experiment_service.start_run(db, experiment_id, data, user.id)
    return run


@router.get("/{experiment_id}/runs", response_model=RunListResponse)
async def list_runs(
    experiment_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    runs, total = await experiment_service.list_runs(db, experiment_id, page, page_size, status)
    return RunListResponse(items=runs, total=total, page=page, page_size=page_size)


@router.get("/runs/{run_id}", response_model=RunResponse)
async def get_run(
    run_id: int,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await experiment_service.get_run(db, run_id)


@router.post("/runs/{run_id}/end", response_model=RunResponse)
async def end_run(
    run_id: int,
    data: RunUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    status = data.status or "completed"
    return await experiment_service.end_run(db, run_id, status)


@router.post("/runs/{run_id}/metrics")
async def log_metrics(
    run_id: int,
    data: MetricBatchLog,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    for m in data.metrics:
        await experiment_service.log_metrics(db, run_id, {m.key: m.value}, m.step)
    return {"status": "logged", "count": len(data.metrics)}


@router.post("/runs/{run_id}/params")
async def log_params(
    run_id: int,
    data: ParamBatchLog,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    params = {p.key: p.value for p in data.params}
    await experiment_service.log_params(db, run_id, params)
    return {"status": "logged", "count": len(data.params)}


@router.post("/compare", response_model=RunComparisonResponse)
async def compare_runs(
    data: RunComparisonRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await experiment_service.compare_runs(db, data.run_ids, data.metric_keys)
    return result


@router.get("/runs/{run_id}/metrics/{metric_key}/history")
async def get_metric_history(
    run_id: int,
    metric_key: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await experiment_service.get_metric_history(db, run_id, metric_key)
