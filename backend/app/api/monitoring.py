"""Monitoring API: drift reports, performance metrics, alert management."""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.monitoring import (
    AlertAcknowledge,
    AlertListResponse,
    AlertResponse,
    AlertRuleCreate,
    AlertRuleResponse,
    PerformanceMetrics,
)
from app.services.monitoring_service import MonitoringService

router = APIRouter()
monitoring_service = MonitoringService()


@router.get("/deployments/{deployment_id}/performance")
async def get_performance(
    deployment_id: int,
    user: User = Depends(get_current_user),
):
    """Get current performance metrics for a deployment."""
    metrics = await monitoring_service.get_performance_metrics(deployment_id)
    return metrics or {"message": "No metrics available"}


@router.get("/deployments/{deployment_id}/performance/timeline")
async def get_performance_timeline(
    deployment_id: int,
    windows: int = Query(24, ge=1, le=168),
    user: User = Depends(get_current_user),
):
    """Get performance metrics over time windows."""
    timeline = await monitoring_service.get_performance_timeline(deployment_id, windows)
    return {"deployment_id": deployment_id, "windows": timeline}


@router.get("/deployments/{deployment_id}/performance/trend")
async def get_metric_trend(
    deployment_id: int,
    metric: str = "latency_p50_ms",
    user: User = Depends(get_current_user),
):
    """Get trend analysis for a specific metric."""
    return await monitoring_service.get_metric_trend(deployment_id, metric)


@router.post("/alert-rules", response_model=AlertRuleResponse, status_code=201)
async def create_alert_rule(
    data: AlertRuleCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new alert rule for a deployment."""
    rule = await monitoring_service.create_alert_rule(db, data, user.id)
    return rule


@router.get("/alerts", response_model=AlertListResponse)
async def list_alerts(
    deployment_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List alerts with optional filtering."""
    alerts, total = await monitoring_service.get_alerts(db, deployment_id, status, page, page_size)
    return AlertListResponse(
        items=[AlertResponse.model_validate(a) for a in alerts],
        total=total, page=page, page_size=page_size,
    )


@router.post("/alerts/{alert_id}/action", response_model=AlertResponse)
async def alert_action(
    alert_id: int,
    data: AlertAcknowledge,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Acknowledge or resolve an alert."""
    if data.action == "acknowledge":
        alert = await monitoring_service.acknowledge_alert(db, alert_id, user.id)
    else:
        alert = await monitoring_service.resolve_alert(db, alert_id)
    return alert


@router.get("/alerts/counts")
async def alert_counts(
    deployment_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get alert counts by status and severity."""
    return await monitoring_service.get_alert_counts(db, deployment_id)
