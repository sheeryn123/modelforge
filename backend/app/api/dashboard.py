"""Dashboard API: aggregated stats, overview data, summaries."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.alert import Alert
from app.models.deployment import Deployment
from app.models.experiment import Experiment, Run
from app.models.model import ModelVersion, RegisteredModel
from app.models.user import User

router = APIRouter()


@router.get("/stats")
async def dashboard_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get aggregated dashboard statistics."""
    model_count = (await db.execute(select(func.count(RegisteredModel.id)))).scalar()
    version_count = (await db.execute(select(func.count(ModelVersion.id)))).scalar()
    experiment_count = (await db.execute(
        select(func.count(Experiment.id)).where(Experiment.lifecycle_stage == "active")
    )).scalar()
    run_count = (await db.execute(select(func.count(Run.id)))).scalar()
    active_deployments = (await db.execute(
        select(func.count(Deployment.id)).where(Deployment.status == "active")
    )).scalar()
    total_deployments = (await db.execute(select(func.count(Deployment.id)))).scalar()
    open_alerts = (await db.execute(
        select(func.count(Alert.id)).where(Alert.status == "open")
    )).scalar()
    production_versions = (await db.execute(
        select(func.count(ModelVersion.id)).where(ModelVersion.stage == "production")
    )).scalar()

    return {
        "models": {"total": model_count, "production_versions": production_versions},
        "versions": {"total": version_count},
        "experiments": {"total": experiment_count, "runs": run_count},
        "deployments": {"total": total_deployments, "active": active_deployments},
        "alerts": {"open": open_alerts},
    }


@router.get("/recent-models")
async def recent_models(
    limit: int = 5,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the most recently updated models."""
    result = await db.execute(
        select(RegisteredModel)
        .order_by(RegisteredModel.updated_at.desc())
        .limit(limit)
    )
    models = result.scalars().all()
    return [
        {
            "id": m.id,
            "name": m.name,
            "framework": m.framework,
            "task_type": m.task_type,
            "updated_at": m.updated_at.isoformat() if m.updated_at else None,
        }
        for m in models
    ]


@router.get("/recent-runs")
async def recent_runs(
    limit: int = 10,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get the most recent experiment runs."""
    result = await db.execute(
        select(Run).order_by(Run.created_at.desc()).limit(limit)
    )
    runs = result.scalars().all()
    return [
        {
            "id": r.id,
            "run_uuid": r.run_uuid,
            "name": r.name,
            "experiment_id": r.experiment_id,
            "status": r.status,
            "start_time": r.start_time.isoformat() if r.start_time else None,
            "duration_seconds": r.duration_seconds,
        }
        for r in runs
    ]


@router.get("/deployment-status")
async def deployment_status(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get status summary for all deployments."""
    result = await db.execute(
        select(Deployment).order_by(Deployment.updated_at.desc())
    )
    deployments = result.scalars().all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "status": d.status,
            "deployment_type": d.deployment_type,
            "model_version_id": d.model_version_id,
            "updated_at": d.updated_at.isoformat() if d.updated_at else None,
        }
        for d in deployments
    ]


@router.get("/alert-summary")
async def alert_summary(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get alert summary by severity."""
    result = await db.execute(
        select(Alert.severity, Alert.status, func.count())
        .group_by(Alert.severity, Alert.status)
    )
    summary = {}
    for severity, status, count in result.all():
        if severity not in summary:
            summary[severity] = {}
        summary[severity][status] = count

    return summary
