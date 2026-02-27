"""Cross-run metric comparison, hyperparameter correlation, and Pareto frontier.

Provides tools for comparing multiple experiment runs to identify the best
configurations and understand hyperparameter-performance relationships.
"""
from collections import defaultdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.models.experiment import Run, RunMetric, RunParam

logger = structlog.get_logger(__name__)


class RunComparator:
    """Compare metrics and parameters across multiple experiment runs."""

    async def compare_runs(
        self,
        db: AsyncSession,
        run_ids: List[int],
        metric_keys: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Compare multiple runs across specified metrics.

        Args:
            db: Database session.
            run_ids: List of run IDs to compare.
            metric_keys: Specific metrics to compare (None = all).

        Returns:
            Comparison dict with metric/param summaries and best run.
        """
        runs = await self._fetch_runs(db, run_ids)
        metrics_by_run = await self._fetch_metrics(db, run_ids, metric_keys)
        params_by_run = await self._fetch_params(db, run_ids)

        # Build metric comparison table
        metric_comparison = self._build_metric_comparison(metrics_by_run, run_ids)

        # Build param comparison table
        param_comparison = self._build_param_comparison(params_by_run, run_ids)

        # Determine the best run (by the first metric, ascending sort for loss, descending for accuracy)
        best_run = self._find_best_run(metric_comparison, run_ids)

        return {
            "runs": runs,
            "metric_comparison": metric_comparison,
            "param_comparison": param_comparison,
            "best_run": best_run,
        }

    async def _fetch_runs(self, db: AsyncSession, run_ids: List[int]) -> List[Dict[str, Any]]:
        """Fetch run records."""
        result = await db.execute(select(Run).where(Run.id.in_(run_ids)))
        runs = result.scalars().all()

        if len(runs) != len(run_ids):
            found = {r.id for r in runs}
            missing = set(run_ids) - found
            raise NotFoundError(f"Runs not found: {missing}")

        return [
            {
                "id": r.id,
                "run_uuid": r.run_uuid,
                "name": r.name,
                "status": r.status,
                "start_time": r.start_time.isoformat() if r.start_time else None,
                "end_time": r.end_time.isoformat() if r.end_time else None,
                "duration_seconds": r.duration_seconds,
            }
            for r in runs
        ]

    async def _fetch_metrics(
        self, db: AsyncSession, run_ids: List[int], metric_keys: Optional[List[str]]
    ) -> Dict[int, Dict[str, List[float]]]:
        """Fetch metrics grouped by run and key."""
        query = select(RunMetric).where(RunMetric.run_id.in_(run_ids))
        if metric_keys:
            query = query.where(RunMetric.key.in_(metric_keys))
        query = query.order_by(RunMetric.step.asc())

        result = await db.execute(query)
        metrics_by_run: Dict[int, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))

        for m in result.scalars().all():
            metrics_by_run[m.run_id][m.key].append(m.value)

        return dict(metrics_by_run)

    async def _fetch_params(
        self, db: AsyncSession, run_ids: List[int]
    ) -> Dict[int, Dict[str, str]]:
        """Fetch params grouped by run."""
        result = await db.execute(
            select(RunParam).where(RunParam.run_id.in_(run_ids))
        )
        params_by_run: Dict[int, Dict[str, str]] = defaultdict(dict)
        for p in result.scalars().all():
            params_by_run[p.run_id][p.key] = p.value
        return dict(params_by_run)

    def _build_metric_comparison(
        self,
        metrics_by_run: Dict[int, Dict[str, List[float]]],
        run_ids: List[int],
    ) -> Dict[str, Dict[str, Any]]:
        """Build a comparison table for metrics across runs.

        For each metric key, produces:
        - per-run: last value, min, max, mean, std
        - overall: best_run_id, variance across runs
        """
        # Collect all metric keys
        all_keys = set()
        for run_metrics in metrics_by_run.values():
            all_keys.update(run_metrics.keys())

        comparison = {}
        for key in sorted(all_keys):
            key_data: Dict[str, Any] = {"runs": {}, "summary": {}}

            values_per_run = []
            for run_id in run_ids:
                run_values = metrics_by_run.get(run_id, {}).get(key, [])
                if run_values:
                    arr = np.array(run_values)
                    last_val = float(arr[-1])
                    key_data["runs"][str(run_id)] = {
                        "last": last_val,
                        "min": float(arr.min()),
                        "max": float(arr.max()),
                        "mean": float(arr.mean()),
                        "std": float(arr.std()),
                        "steps": len(run_values),
                    }
                    values_per_run.append(last_val)
                else:
                    key_data["runs"][str(run_id)] = None

            if values_per_run:
                arr_all = np.array(values_per_run)
                # Heuristic: if key contains "loss" or "error", lower is better
                is_lower_better = any(
                    term in key.lower() for term in ["loss", "error", "mse", "mae", "rmse"]
                )
                if is_lower_better:
                    best_idx = int(np.argmin(arr_all))
                else:
                    best_idx = int(np.argmax(arr_all))

                # Map back to run_id
                runs_with_values = [
                    rid for rid in run_ids
                    if metrics_by_run.get(rid, {}).get(key)
                ]
                best_run_id = runs_with_values[best_idx] if best_idx < len(runs_with_values) else None

                key_data["summary"] = {
                    "best_run_id": best_run_id,
                    "best_value": float(arr_all[best_idx]),
                    "mean_across_runs": float(arr_all.mean()),
                    "std_across_runs": float(arr_all.std()),
                    "lower_is_better": is_lower_better,
                }

            comparison[key] = key_data

        return comparison

    def _build_param_comparison(
        self,
        params_by_run: Dict[int, Dict[str, str]],
        run_ids: List[int],
    ) -> Dict[str, Dict[str, str]]:
        """Build a comparison table for parameters."""
        all_keys = set()
        for run_params in params_by_run.values():
            all_keys.update(run_params.keys())

        comparison = {}
        for key in sorted(all_keys):
            comparison[key] = {}
            for run_id in run_ids:
                comparison[key][str(run_id)] = params_by_run.get(run_id, {}).get(key, "N/A")

        return comparison

    def _find_best_run(
        self,
        metric_comparison: Dict[str, Dict[str, Any]],
        run_ids: List[int],
    ) -> Optional[Dict[str, Any]]:
        """Identify the best run using a simple scoring heuristic.

        Each run gets a score based on how many metrics it ranks best in.
        """
        if not metric_comparison:
            return None

        scores: Dict[int, int] = defaultdict(int)
        for key, data in metric_comparison.items():
            summary = data.get("summary", {})
            best_id = summary.get("best_run_id")
            if best_id is not None:
                scores[best_id] += 1

        if not scores:
            return None

        best_id = max(scores, key=scores.get)
        return {
            "run_id": best_id,
            "wins": scores[best_id],
            "total_metrics": len(metric_comparison),
        }

    def compute_pareto_frontier(
        self,
        points: List[Tuple[float, float]],
        run_ids: List[int],
        maximize_x: bool = True,
        maximize_y: bool = True,
    ) -> List[int]:
        """Compute the Pareto frontier for two objectives.

        A point is Pareto-optimal if no other point is better in both objectives.

        Args:
            points: List of (metric_x, metric_y) tuples, one per run.
            run_ids: Corresponding run IDs.
            maximize_x: Whether to maximize the X objective.
            maximize_y: Whether to maximize the Y objective.

        Returns:
            List of run_ids on the Pareto frontier.
        """
        if len(points) != len(run_ids):
            raise ValueError("Points and run_ids must have the same length")

        n = len(points)
        is_pareto = [True] * n

        for i in range(n):
            if not is_pareto[i]:
                continue
            for j in range(n):
                if i == j or not is_pareto[j]:
                    continue

                xi, yi = points[i]
                xj, yj = points[j]

                # Check if j dominates i
                x_better = (xj >= xi if maximize_x else xj <= xi)
                y_better = (yj >= yi if maximize_y else yj <= yi)
                x_strict = (xj > xi if maximize_x else xj < xi)
                y_strict = (yj > yi if maximize_y else yj < yi)

                if x_better and y_better and (x_strict or y_strict):
                    is_pareto[i] = False
                    break

        return [run_ids[i] for i in range(n) if is_pareto[i]]

    def compute_hyperparameter_correlation(
        self,
        param_values: List[float],
        metric_values: List[float],
    ) -> Dict[str, float]:
        """Compute correlation between a hyperparameter and a metric.

        Uses Pearson and Spearman correlation coefficients.

        Args:
            param_values: Numeric hyperparameter values across runs.
            metric_values: Corresponding metric values.

        Returns:
            Dict with pearson_r, pearson_p, spearman_r, spearman_p.
        """
        from scipy import stats

        if len(param_values) < 3:
            return {"pearson_r": 0.0, "pearson_p": 1.0, "spearman_r": 0.0, "spearman_p": 1.0}

        x = np.array(param_values, dtype=np.float64)
        y = np.array(metric_values, dtype=np.float64)

        # Handle constant arrays
        if np.std(x) < 1e-12 or np.std(y) < 1e-12:
            return {"pearson_r": 0.0, "pearson_p": 1.0, "spearman_r": 0.0, "spearman_p": 1.0}

        pearson_r, pearson_p = stats.pearsonr(x, y)
        spearman_r, spearman_p = stats.spearmanr(x, y)

        return {
            "pearson_r": float(pearson_r),
            "pearson_p": float(pearson_p),
            "spearman_r": float(spearman_r),
            "spearman_p": float(spearman_p),
        }
