"""Monitoring service: drift detection, performance tracking, alert management."""
from typing import Any, Dict, List, Optional

import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.alert import Alert, AlertRule
from app.models.deployment import Deployment, InferenceLog
from app.monitoring.alerting import AlertEvaluator
from app.monitoring.drift_detector import DriftDetector
from app.monitoring.feature_monitor import FeatureMonitor
from app.monitoring.performance_tracker import PerformanceTracker
from app.schemas.monitoring import AlertRuleCreate


class MonitoringService:
    """Orchestrates monitoring subsystems for deployments."""

    def __init__(self):
        self._drift_detector = DriftDetector()
        self._alert_evaluator = AlertEvaluator()
        self._trackers: Dict[int, PerformanceTracker] = {}
        self._feature_monitors: Dict[int, FeatureMonitor] = {}

    def get_tracker(self, deployment_id: int) -> PerformanceTracker:
        if deployment_id not in self._trackers:
            self._trackers[deployment_id] = PerformanceTracker()
        return self._trackers[deployment_id]

    def get_feature_monitor(self, deployment_id: int) -> FeatureMonitor:
        if deployment_id not in self._feature_monitors:
            self._feature_monitors[deployment_id] = FeatureMonitor()
        return self._feature_monitors[deployment_id]

    async def compute_drift_report(
        self,
        db: AsyncSession,
        deployment_id: int,
        reference_data: Dict[str, np.ndarray],
        current_data: Dict[str, np.ndarray],
        features: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Compute drift between reference and current data for a deployment."""
        if features:
            reference_data = {k: v for k, v in reference_data.items() if k in features}
            current_data = {k: v for k, v in current_data.items() if k in features}

        report = self._drift_detector.detect_multivariate_drift(reference_data, current_data)
        report["deployment_id"] = deployment_id
        return report

    async def get_performance_metrics(
        self, deployment_id: int
    ) -> Optional[Dict[str, Any]]:
        """Get current performance metrics for a deployment."""
        tracker = self.get_tracker(deployment_id)
        metrics = tracker.get_current_metrics()
        return metrics.to_dict() if metrics else None

    async def get_performance_timeline(
        self, deployment_id: int, n_windows: int = 24
    ) -> List[Dict[str, Any]]:
        """Get performance timeline for a deployment."""
        tracker = self.get_tracker(deployment_id)
        windows = tracker.get_timeline(n_windows)
        return [w.to_dict() for w in windows]

    async def get_metric_trend(
        self, deployment_id: int, metric_name: str
    ) -> Dict[str, Any]:
        """Get trend analysis for a specific metric."""
        tracker = self.get_tracker(deployment_id)
        return tracker.get_trend(metric_name)

    async def create_alert_rule(
        self, db: AsyncSession, data: AlertRuleCreate, user_id: int
    ) -> AlertRule:
        """Create a new alert rule for a deployment."""
        # Verify deployment exists
        result = await db.execute(
            select(Deployment).where(Deployment.id == data.deployment_id)
        )
        if result.scalar_one_or_none() is None:
            raise NotFoundError(f"Deployment {data.deployment_id} not found")

        rule = AlertRule(
            name=data.name,
            deployment_id=data.deployment_id,
            metric_type=data.metric_type,
            condition=data.condition,
            threshold=data.threshold,
            window_minutes=data.window_minutes,
            cooldown_minutes=data.cooldown_minutes,
            severity=data.severity,
            notification_channels=data.notification_channels,
            created_by=user_id,
        )
        db.add(rule)
        await db.flush()
        await db.refresh(rule)
        return rule

    async def evaluate_alerts(
        self, db: AsyncSession, deployment_id: int, metrics: Dict[str, float]
    ) -> List[Alert]:
        """Evaluate all alert rules for a deployment."""
        return await self._alert_evaluator.evaluate_all_rules(db, deployment_id, metrics)

    async def acknowledge_alert(
        self, db: AsyncSession, alert_id: int, user_id: int
    ) -> Alert:
        return await self._alert_evaluator.acknowledge_alert(db, alert_id, user_id)

    async def resolve_alert(self, db: AsyncSession, alert_id: int) -> Alert:
        return await self._alert_evaluator.resolve_alert(db, alert_id)

    async def get_alerts(
        self,
        db: AsyncSession,
        deployment_id: Optional[int] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[List[Alert], int]:
        """Get alerts with optional filtering."""
        from sqlalchemy import func as sqla_func

        query = select(Alert)
        if deployment_id:
            query = query.where(Alert.deployment_id == deployment_id)
        if status:
            query = query.where(Alert.status == status)

        count_query = select(sqla_func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        query = query.order_by(Alert.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    async def get_alert_counts(
        self, db: AsyncSession, deployment_id: Optional[int] = None
    ) -> Dict[str, int]:
        return await self._alert_evaluator.get_alert_counts(db, deployment_id)
