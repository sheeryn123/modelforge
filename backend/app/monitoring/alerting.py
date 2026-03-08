"""Threshold-based alerting for drift, accuracy degradation, and latency spikes.

Evaluates alert rules against current metrics and fires alerts when thresholds
are breached, with cooldown to prevent alert fatigue.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import structlog
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert, AlertRule

logger = structlog.get_logger(__name__)


class AlertEvaluator:
    """Evaluates alert rules against metric values and manages alert lifecycle."""

    async def evaluate_rule(
        self,
        db: AsyncSession,
        rule: AlertRule,
        metric_value: float,
    ) -> Optional[Alert]:
        """Evaluate a single alert rule against a metric value.

        Fires an alert if the condition is met and cooldown has elapsed
        since the last alert for this rule.

        Args:
            db: Database session.
            rule: The alert rule to evaluate.
            metric_value: Current metric value.

        Returns:
            A new Alert if fired, None otherwise.
        """
        if not rule.is_active:
            return None

        # Check if the condition is triggered
        triggered = rule.evaluate(metric_value)
        if not triggered:
            return None

        # Check cooldown
        if not await self._check_cooldown(db, rule):
            logger.debug(
                "Alert suppressed (cooldown)",
                rule_id=rule.id,
                rule_name=rule.name,
            )
            return None

        # Fire the alert
        message = self._format_alert_message(rule, metric_value)

        alert = Alert(
            rule_id=rule.id,
            deployment_id=rule.deployment_id,
            severity=rule.severity,
            message=message,
            metric_value=metric_value,
            threshold_value=rule.threshold,
            status="open",
        )
        db.add(alert)
        await db.flush()
        await db.refresh(alert)

        logger.warning(
            "Alert fired",
            alert_id=alert.id,
            rule_name=rule.name,
            severity=rule.severity,
            metric_value=metric_value,
            threshold=rule.threshold,
        )

        return alert

    async def evaluate_all_rules(
        self,
        db: AsyncSession,
        deployment_id: int,
        metrics: Dict[str, float],
    ) -> List[Alert]:
        """Evaluate all active rules for a deployment against current metrics.

        Args:
            db: Database session.
            deployment_id: Deployment ID to check rules for.
            metrics: Dict mapping metric_type to current value.

        Returns:
            List of newly fired alerts.
        """
        result = await db.execute(
            select(AlertRule).where(
                AlertRule.deployment_id == deployment_id,
                AlertRule.is_active == True,  # noqa: E712
            )
        )
        rules = result.scalars().all()

        fired_alerts = []
        for rule in rules:
            metric_value = metrics.get(rule.metric_type)
            if metric_value is None:
                continue

            alert = await self.evaluate_rule(db, rule, metric_value)
            if alert is not None:
                fired_alerts.append(alert)

        return fired_alerts

    async def acknowledge_alert(
        self,
        db: AsyncSession,
        alert_id: int,
        user_id: int,
    ) -> Alert:
        """Acknowledge an open alert.

        Args:
            db: Database session.
            alert_id: Alert ID.
            user_id: User acknowledging the alert.

        Returns:
            Updated Alert.
        """
        result = await db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if alert is None:
            from app.core.exceptions import NotFoundError
            raise NotFoundError(f"Alert {alert_id} not found")

        alert.status = "acknowledged"
        alert.acknowledged_by = user_id
        alert.acknowledged_at = datetime.now(timezone.utc)
        await db.flush()

        logger.info("Alert acknowledged", alert_id=alert_id, user_id=user_id)
        return alert

    async def resolve_alert(
        self,
        db: AsyncSession,
        alert_id: int,
    ) -> Alert:
        """Mark an alert as resolved.

        Args:
            db: Database session.
            alert_id: Alert ID.

        Returns:
            Updated Alert.
        """
        result = await db.execute(select(Alert).where(Alert.id == alert_id))
        alert = result.scalar_one_or_none()
        if alert is None:
            from app.core.exceptions import NotFoundError
            raise NotFoundError(f"Alert {alert_id} not found")

        alert.status = "resolved"
        alert.resolved_at = datetime.now(timezone.utc)
        await db.flush()

        logger.info("Alert resolved", alert_id=alert_id)
        return alert

    async def get_active_alerts(
        self,
        db: AsyncSession,
        deployment_id: Optional[int] = None,
        severity: Optional[str] = None,
    ) -> List[Alert]:
        """Get all active (open or acknowledged) alerts.

        Args:
            db: Database session.
            deployment_id: Optional filter by deployment.
            severity: Optional filter by severity.

        Returns:
            List of active alerts, newest first.
        """
        query = select(Alert).where(Alert.status.in_(["open", "acknowledged"]))
        if deployment_id is not None:
            query = query.where(Alert.deployment_id == deployment_id)
        if severity is not None:
            query = query.where(Alert.severity == severity)
        query = query.order_by(Alert.created_at.desc())

        result = await db.execute(query)
        return list(result.scalars().all())

    async def get_alert_counts(
        self,
        db: AsyncSession,
        deployment_id: Optional[int] = None,
    ) -> Dict[str, int]:
        """Get alert counts grouped by status and severity.

        Returns:
            Dict with counts per status and severity.
        """
        counts: Dict[str, int] = {
            "open": 0,
            "acknowledged": 0,
            "resolved": 0,
            "total_active": 0,
            "critical": 0,
            "warning": 0,
            "info": 0,
        }

        query = select(Alert.status, Alert.severity, func.count()).group_by(
            Alert.status, Alert.severity
        )
        if deployment_id is not None:
            query = query.where(Alert.deployment_id == deployment_id)

        result = await db.execute(query)
        for status, severity, count in result.all():
            counts[status] = counts.get(status, 0) + count
            counts[severity] = counts.get(severity, 0) + count
            if status in ("open", "acknowledged"):
                counts["total_active"] += count

        return counts

    async def _check_cooldown(self, db: AsyncSession, rule: AlertRule) -> bool:
        """Check if the cooldown period has elapsed since the last alert.

        Returns True if it's OK to fire a new alert.
        """
        if rule.cooldown_minutes <= 0:
            return True

        cutoff = datetime.now(timezone.utc) - timedelta(minutes=rule.cooldown_minutes)

        result = await db.execute(
            select(func.count()).where(
                Alert.rule_id == rule.id,
                Alert.created_at >= cutoff,
            )
        )
        recent_count = result.scalar()
        return recent_count == 0

    def _format_alert_message(self, rule: AlertRule, metric_value: float) -> str:
        """Format a human-readable alert message."""
        condition_map = {
            "gt": "exceeded",
            "gte": "reached or exceeded",
            "lt": "dropped below",
            "lte": "dropped to or below",
            "eq": "equals",
        }
        condition_text = condition_map.get(rule.condition, rule.condition)

        return (
            f"[{rule.severity.upper()}] {rule.name}: "
            f"{rule.metric_type} {condition_text} threshold "
            f"(value: {metric_value:.4f}, threshold: {rule.threshold:.4f}) "
            f"for deployment {rule.deployment_id}"
        )
