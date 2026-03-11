"""Experiment service: CRUD for experiments and runs, metric/param management."""
from typing import Dict, List, Optional, Tuple, Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError
from app.experiments.comparator import RunComparator
from app.experiments.tracker import ExperimentTracker
from app.models.experiment import Experiment, Run, RunMetric, RunParam
from app.schemas.experiment import ExperimentCreate, ExperimentUpdate, RunCreate


class ExperimentService:
    """Service for experiment and run management."""

    def __init__(self):
        self._tracker = ExperimentTracker()
        self._comparator = RunComparator()

    async def create_experiment(
        self, db: AsyncSession, data: ExperimentCreate, owner_id: int
    ) -> Experiment:
        return await self._tracker.create_experiment(
            db, data.name, data.description, owner_id, data.tags
        )

    async def get_experiment(self, db: AsyncSession, experiment_id: int) -> Experiment:
        result = await db.execute(
            select(Experiment)
            .options(selectinload(Experiment.runs))
            .where(Experiment.id == experiment_id)
        )
        exp = result.scalar_one_or_none()
        if exp is None:
            raise NotFoundError(f"Experiment {experiment_id} not found")
        return exp

    async def list_experiments(
        self,
        db: AsyncSession,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
    ) -> Tuple[List[Experiment], int]:
        query = select(Experiment).options(selectinload(Experiment.runs))
        if search:
            query = query.where(Experiment.name.ilike(f"%{search}%"))
        query = query.where(Experiment.lifecycle_stage == "active")

        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        query = query.order_by(Experiment.updated_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    async def update_experiment(
        self, db: AsyncSession, experiment_id: int, data: ExperimentUpdate
    ) -> Experiment:
        exp = await self.get_experiment(db, experiment_id)
        if data.description is not None:
            exp.description = data.description
        if data.tags is not None:
            exp.tags = data.tags
        if data.lifecycle_stage is not None:
            exp.lifecycle_stage = data.lifecycle_stage
        await db.flush()
        await db.refresh(exp)
        return exp

    async def start_run(
        self, db: AsyncSession, experiment_id: int, data: RunCreate, user_id: int
    ) -> Run:
        return await self._tracker.start_run(
            db,
            experiment_id,
            name=data.name,
            source_type=data.source_type,
            source_name=data.source_name,
            git_commit=data.git_commit,
            user_id=user_id,
            tags=data.tags,
            params=data.params,
            dataset_version_id=data.dataset_version_id,
        )

    async def end_run(
        self, db: AsyncSession, run_id: int, status: str = "completed"
    ) -> Run:
        return await self._tracker.end_run(db, run_id, status)

    async def get_run(self, db: AsyncSession, run_id: int) -> Run:
        result = await db.execute(
            select(Run)
            .options(
                selectinload(Run.metrics),
                selectinload(Run.params),
                selectinload(Run.artifacts),
            )
            .where(Run.id == run_id)
        )
        run = result.scalar_one_or_none()
        if run is None:
            raise NotFoundError(f"Run {run_id} not found")
        return run

    async def list_runs(
        self,
        db: AsyncSession,
        experiment_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> Tuple[List[Run], int]:
        query = (
            select(Run)
            .options(selectinload(Run.metrics), selectinload(Run.params))
            .where(Run.experiment_id == experiment_id)
        )
        if status:
            query = query.where(Run.status == status)

        count_query = select(func.count()).select_from(query.subquery())
        total = (await db.execute(count_query)).scalar()

        query = query.order_by(Run.start_time.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(query)
        return list(result.scalars().all()), total

    async def log_metrics(
        self, db: AsyncSession, run_id: int, metrics: Dict[str, float], step: int = 0
    ) -> None:
        await self._tracker.log_metrics(db, run_id, metrics, step)

    async def log_params(
        self, db: AsyncSession, run_id: int, params: Dict[str, str]
    ) -> None:
        await self._tracker.log_params(db, run_id, params)

    async def compare_runs(
        self,
        db: AsyncSession,
        run_ids: List[int],
        metric_keys: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return await self._comparator.compare_runs(db, run_ids, metric_keys)

    async def get_metric_history(
        self, db: AsyncSession, run_id: int, metric_key: str
    ) -> List[Dict[str, Any]]:
        return await self._tracker.get_metric_history(db, run_id, metric_key)
