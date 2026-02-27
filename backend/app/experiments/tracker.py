"""Experiment run tracking: log params, metrics, artifacts, and system info.

Provides a programmatic API for logging ML experiment runs, similar to
MLflow's tracking interface but with async DB support.
"""
import platform
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.experiment import (
    DatasetVersion,
    Experiment,
    Run,
    RunArtifact,
    RunMetric,
    RunParam,
)
from app.registry.model_store import get_model_store

logger = structlog.get_logger(__name__)


def _collect_system_info() -> Dict[str, Any]:
    """Collect system information for reproducibility."""
    import sys
    info = {
        "python_version": sys.version,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "machine": platform.machine(),
    }

    try:
        import torch
        info["torch_version"] = torch.__version__
        info["cuda_available"] = torch.cuda.is_available()
        if torch.cuda.is_available():
            info["cuda_version"] = torch.version.cuda
            info["gpu_count"] = torch.cuda.device_count()
            info["gpu_name"] = torch.cuda.get_device_name(0)
    except ImportError:
        pass

    try:
        import numpy
        info["numpy_version"] = numpy.__version__
    except ImportError:
        pass

    try:
        import sklearn
        info["sklearn_version"] = sklearn.__version__
    except ImportError:
        pass

    return info


class ExperimentTracker:
    """Manage experiment runs with parameter, metric, and artifact logging."""

    async def create_experiment(
        self,
        db: AsyncSession,
        name: str,
        description: Optional[str] = None,
        owner_id: Optional[int] = None,
        tags: Optional[List[str]] = None,
    ) -> Experiment:
        """Create a new experiment."""
        # Check uniqueness
        existing = await db.execute(
            select(Experiment).where(Experiment.name == name)
        )
        if existing.scalar_one_or_none() is not None:
            raise ConflictError(f"Experiment '{name}' already exists")

        experiment = Experiment(
            name=name,
            description=description,
            owner_id=owner_id,
            tags=tags or [],
        )
        db.add(experiment)
        await db.flush()
        await db.refresh(experiment)
        return experiment

    async def start_run(
        self,
        db: AsyncSession,
        experiment_id: int,
        name: Optional[str] = None,
        source_type: Optional[str] = None,
        source_name: Optional[str] = None,
        git_commit: Optional[str] = None,
        user_id: Optional[int] = None,
        tags: Optional[List[str]] = None,
        params: Optional[Dict[str, str]] = None,
        dataset_version_id: Optional[int] = None,
        collect_system: bool = True,
    ) -> Run:
        """Start a new run in an experiment.

        Args:
            db: Database session.
            experiment_id: Parent experiment ID.
            name: Human-readable run name.
            source_type: Source type (e.g., "NOTEBOOK", "LOCAL", "PROJECT").
            source_name: Source file or project name.
            git_commit: Git commit hash for reproducibility.
            user_id: User who started the run.
            tags: Run tags for filtering.
            params: Initial hyperparameters to log.
            dataset_version_id: Link to a specific dataset version.
            collect_system: Whether to collect system info.

        Returns:
            The created Run with a unique run_uuid.
        """
        # Verify experiment exists
        exp = await db.execute(
            select(Experiment).where(Experiment.id == experiment_id)
        )
        if exp.scalar_one_or_none() is None:
            raise NotFoundError(f"Experiment {experiment_id} not found")

        run_uuid = str(uuid.uuid4())
        system_info = _collect_system_info() if collect_system else {}

        run = Run(
            run_uuid=run_uuid,
            experiment_id=experiment_id,
            name=name or f"run-{run_uuid[:8]}",
            status="running",
            source_type=source_type,
            source_name=source_name,
            git_commit=git_commit,
            user_id=user_id,
            tags=tags or [],
            system_info=system_info,
            dataset_version_id=dataset_version_id,
        )
        db.add(run)
        await db.flush()

        # Log initial params
        if params:
            await self.log_params(db, run.id, params)

        await db.refresh(run)
        logger.info("Run started", run_uuid=run_uuid, experiment_id=experiment_id)
        return run

    async def end_run(
        self,
        db: AsyncSession,
        run_id: int,
        status: str = "completed",
    ) -> Run:
        """End a run by setting its status and end time.

        Args:
            status: Final status ("completed", "failed", "killed").
        """
        result = await db.execute(select(Run).where(Run.id == run_id))
        run = result.scalar_one_or_none()
        if run is None:
            raise NotFoundError(f"Run {run_id} not found")

        if run.status != "running":
            raise ConflictError(f"Run {run_id} is not running (status: {run.status})")

        run.status = status
        run.end_time = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(run)

        logger.info("Run ended", run_id=run_id, status=status)
        return run

    async def log_metric(
        self,
        db: AsyncSession,
        run_id: int,
        key: str,
        value: float,
        step: int = 0,
    ) -> RunMetric:
        """Log a single metric data-point for a run."""
        metric = RunMetric(
            run_id=run_id,
            key=key,
            value=value,
            step=step,
            timestamp=datetime.now(timezone.utc),
        )
        db.add(metric)
        await db.flush()
        return metric

    async def log_metrics(
        self,
        db: AsyncSession,
        run_id: int,
        metrics: Dict[str, float],
        step: int = 0,
    ) -> List[RunMetric]:
        """Log multiple metrics at the same step."""
        now = datetime.now(timezone.utc)
        records = []
        for key, value in metrics.items():
            m = RunMetric(run_id=run_id, key=key, value=value, step=step, timestamp=now)
            db.add(m)
            records.append(m)
        await db.flush()
        return records

    async def log_param(
        self,
        db: AsyncSession,
        run_id: int,
        key: str,
        value: str,
    ) -> RunParam:
        """Log a single parameter for a run (key must be unique per run)."""
        # Check for duplicates
        existing = await db.execute(
            select(RunParam).where(RunParam.run_id == run_id, RunParam.key == key)
        )
        if existing.scalar_one_or_none() is not None:
            raise ConflictError(f"Parameter '{key}' already logged for run {run_id}")

        param = RunParam(run_id=run_id, key=key, value=str(value))
        db.add(param)
        await db.flush()
        return param

    async def log_params(
        self,
        db: AsyncSession,
        run_id: int,
        params: Dict[str, str],
    ) -> List[RunParam]:
        """Log multiple parameters at once."""
        records = []
        for key, value in params.items():
            p = RunParam(run_id=run_id, key=key, value=str(value))
            db.add(p)
            records.append(p)
        await db.flush()
        return records

    async def log_artifact(
        self,
        db: AsyncSession,
        run_id: int,
        name: str,
        data: bytes,
        artifact_type: Optional[str] = None,
    ) -> RunArtifact:
        """Upload an artifact and log it for a run.

        The artifact is stored in S3/MinIO under the run's artifact path.
        """
        result = await db.execute(select(Run).where(Run.id == run_id))
        run = result.scalar_one_or_none()
        if run is None:
            raise NotFoundError(f"Run {run_id} not found")

        store = get_model_store()
        artifact_key = f"runs/{run.run_uuid}/{name}"
        uri, checksum, size = store.upload_artifact(
            model_name="_experiments",
            version=run.run_uuid,
            filename=name,
            data=data,
        )

        artifact = RunArtifact(
            run_id=run_id,
            name=name,
            artifact_uri=uri,
            artifact_type=artifact_type,
            size_bytes=size,
            checksum=checksum,
        )
        db.add(artifact)
        await db.flush()
        await db.refresh(artifact)

        logger.info("Artifact logged", run_id=run_id, name=name, size_bytes=size)
        return artifact

    async def get_run_metrics(
        self,
        db: AsyncSession,
        run_id: int,
        key: Optional[str] = None,
    ) -> List[RunMetric]:
        """Get metrics for a run, optionally filtered by key."""
        query = select(RunMetric).where(RunMetric.run_id == run_id)
        if key:
            query = query.where(RunMetric.key == key)
        query = query.order_by(RunMetric.step.asc(), RunMetric.timestamp.asc())
        result = await db.execute(query)
        return list(result.scalars().all())

    async def get_run_params(self, db: AsyncSession, run_id: int) -> List[RunParam]:
        """Get all parameters for a run."""
        result = await db.execute(
            select(RunParam).where(RunParam.run_id == run_id)
        )
        return list(result.scalars().all())

    async def get_metric_history(
        self,
        db: AsyncSession,
        run_id: int,
        metric_key: str,
    ) -> List[Dict[str, Any]]:
        """Get the full step-by-step history of a metric."""
        result = await db.execute(
            select(RunMetric)
            .where(RunMetric.run_id == run_id, RunMetric.key == metric_key)
            .order_by(RunMetric.step.asc())
        )
        return [
            {"step": m.step, "value": m.value, "timestamp": m.timestamp.isoformat()}
            for m in result.scalars().all()
        ]
