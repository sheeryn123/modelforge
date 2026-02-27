"""Dataset fingerprinting, version tracking, and diff detection.

Provides tools for creating reproducible dataset versions with content
fingerprints, schema tracking, and change detection between versions.
"""
import hashlib
import json
from typing import Any, Dict, List, Optional

import numpy as np
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.models.experiment import DatasetVersion

logger = structlog.get_logger(__name__)


def compute_dataframe_fingerprint(data: Any) -> str:
    """Compute a SHA-256 fingerprint for a pandas DataFrame or numpy array.

    The fingerprint is based on:
    - Column names and dtypes (for DataFrames)
    - Shape
    - Content hash (sampled for large datasets)

    Args:
        data: A pandas DataFrame or numpy ndarray.

    Returns:
        SHA-256 hex digest string.
    """
    hasher = hashlib.sha256()

    if hasattr(data, "columns"):
        # pandas DataFrame
        hasher.update(str(list(data.columns)).encode())
        hasher.update(str(list(data.dtypes)).encode())
        hasher.update(str(data.shape).encode())

        # For large datasets, sample rows for fingerprinting
        if len(data) > 10000:
            sample = data.sample(n=10000, random_state=42)
            hasher.update(sample.to_csv(index=False).encode())
        else:
            hasher.update(data.to_csv(index=False).encode())
    elif isinstance(data, np.ndarray):
        hasher.update(str(data.shape).encode())
        hasher.update(str(data.dtype).encode())
        hasher.update(data.tobytes())
    elif isinstance(data, bytes):
        hasher.update(data)
    elif isinstance(data, str):
        hasher.update(data.encode())
    else:
        hasher.update(json.dumps(data, sort_keys=True, default=str).encode())

    return hasher.hexdigest()


def compute_dataframe_statistics(data: Any) -> Dict[str, Any]:
    """Compute summary statistics for a DataFrame.

    Returns per-column stats including count, mean, std, min, max, nulls,
    and distribution quantiles.
    """
    stats: Dict[str, Any] = {
        "row_count": len(data),
        "column_count": len(data.columns) if hasattr(data, "columns") else 0,
        "columns": {},
    }

    if not hasattr(data, "columns"):
        return stats

    for col in data.columns:
        col_stats: Dict[str, Any] = {
            "dtype": str(data[col].dtype),
            "null_count": int(data[col].isnull().sum()),
            "null_pct": float(data[col].isnull().mean()),
            "unique_count": int(data[col].nunique()),
        }

        if np.issubdtype(data[col].dtype, np.number):
            desc = data[col].describe()
            col_stats.update({
                "mean": float(desc["mean"]),
                "std": float(desc["std"]),
                "min": float(desc["min"]),
                "p25": float(desc["25%"]),
                "p50": float(desc["50%"]),
                "p75": float(desc["75%"]),
                "max": float(desc["max"]),
            })
        elif data[col].dtype == object or str(data[col].dtype) == "category":
            value_counts = data[col].value_counts().head(20)
            col_stats["top_values"] = {str(k): int(v) for k, v in value_counts.items()}

        stats["columns"][col] = col_stats

    return stats


def extract_dataframe_schema(data: Any) -> Dict[str, Any]:
    """Extract the schema (column names and types) from a DataFrame."""
    if not hasattr(data, "columns"):
        if isinstance(data, np.ndarray):
            return {"type": "ndarray", "shape": list(data.shape), "dtype": str(data.dtype)}
        return {"type": str(type(data).__name__)}

    schema = {
        "type": "dataframe",
        "columns": [
            {"name": str(col), "dtype": str(data[col].dtype)}
            for col in data.columns
        ],
    }
    return schema


def compute_version_diff(
    old_stats: Dict[str, Any],
    new_stats: Dict[str, Any],
) -> Dict[str, Any]:
    """Compute a diff summary between two dataset version statistics.

    Detects:
    - Added/removed columns
    - Row count changes
    - Distribution shifts (mean/std changes)
    - Null rate changes

    Args:
        old_stats: Statistics from the parent version.
        new_stats: Statistics from the new version.

    Returns:
        Diff summary dict.
    """
    diff: Dict[str, Any] = {
        "row_count_change": new_stats.get("row_count", 0) - old_stats.get("row_count", 0),
        "column_changes": {},
        "added_columns": [],
        "removed_columns": [],
        "modified_columns": [],
    }

    old_cols = set(old_stats.get("columns", {}).keys())
    new_cols = set(new_stats.get("columns", {}).keys())

    diff["added_columns"] = sorted(new_cols - old_cols)
    diff["removed_columns"] = sorted(old_cols - new_cols)

    # Check shared columns for changes
    for col in sorted(old_cols & new_cols):
        old_col = old_stats["columns"][col]
        new_col = new_stats["columns"][col]

        changes = {}

        # Type change
        if old_col.get("dtype") != new_col.get("dtype"):
            changes["dtype_change"] = {"from": old_col.get("dtype"), "to": new_col.get("dtype")}

        # Null rate change
        old_null = old_col.get("null_pct", 0)
        new_null = new_col.get("null_pct", 0)
        if abs(old_null - new_null) > 0.01:
            changes["null_pct_change"] = {"from": old_null, "to": new_null}

        # Numerical distribution change
        if "mean" in old_col and "mean" in new_col:
            old_mean, new_mean = old_col["mean"], new_col["mean"]
            old_std = old_col.get("std", 1.0) or 1.0
            # Relative shift in standard deviations
            shift = abs(new_mean - old_mean) / max(old_std, 1e-9)
            if shift > 0.5:  # More than 0.5 std shift
                changes["mean_shift"] = {
                    "from": old_mean,
                    "to": new_mean,
                    "shift_std": round(shift, 3),
                }

        # Unique count change
        old_uniq = old_col.get("unique_count", 0)
        new_uniq = new_col.get("unique_count", 0)
        if old_uniq > 0 and abs(new_uniq - old_uniq) / max(old_uniq, 1) > 0.1:
            changes["unique_count_change"] = {"from": old_uniq, "to": new_uniq}

        if changes:
            diff["column_changes"][col] = changes
            diff["modified_columns"].append(col)

    diff["has_breaking_changes"] = bool(diff["removed_columns"]) or bool(
        any("dtype_change" in v for v in diff["column_changes"].values())
    )

    return diff


class DatasetVersionManager:
    """Manage dataset versions with fingerprinting and diff tracking."""

    async def register_version(
        self,
        db: AsyncSession,
        name: str,
        version: str,
        data: Any,
        source_uri: Optional[str] = None,
        parent_version_id: Optional[int] = None,
        created_by: Optional[int] = None,
    ) -> DatasetVersion:
        """Register a new dataset version.

        Computes fingerprint, statistics, schema, and (if parent exists) a diff.

        Args:
            db: Database session.
            name: Dataset name.
            version: Version string.
            data: The dataset (DataFrame, ndarray, or bytes).
            source_uri: Original data source URI.
            parent_version_id: ID of the parent version (for diff).
            created_by: User ID.

        Returns:
            Created DatasetVersion record.
        """
        # Check uniqueness
        existing = await db.execute(
            select(DatasetVersion).where(
                DatasetVersion.name == name,
                DatasetVersion.version == version,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise ConflictError(f"Dataset version '{name}:{version}' already exists")

        fingerprint = compute_dataframe_fingerprint(data)
        schema = extract_dataframe_schema(data)
        statistics = compute_dataframe_statistics(data) if hasattr(data, "columns") else {}

        row_count = len(data) if hasattr(data, "__len__") else None
        column_count = len(data.columns) if hasattr(data, "columns") else None

        # Compute diff against parent
        diff_summary = None
        if parent_version_id is not None:
            parent = await db.execute(
                select(DatasetVersion).where(DatasetVersion.id == parent_version_id)
            )
            parent_version = parent.scalar_one_or_none()
            if parent_version and parent_version.statistics:
                diff_summary = compute_version_diff(parent_version.statistics, statistics)

        dv = DatasetVersion(
            name=name,
            version=version,
            fingerprint=fingerprint,
            row_count=row_count,
            column_count=column_count,
            schema_=schema,
            statistics=statistics,
            source_uri=source_uri,
            parent_version_id=parent_version_id,
            diff_summary=diff_summary,
            created_by=created_by,
        )
        db.add(dv)
        await db.flush()
        await db.refresh(dv)

        logger.info(
            "Dataset version registered",
            name=name,
            version=version,
            fingerprint=fingerprint[:12],
            rows=row_count,
        )
        return dv

    async def get_version(
        self, db: AsyncSession, name: str, version: str
    ) -> DatasetVersion:
        """Get a specific dataset version."""
        result = await db.execute(
            select(DatasetVersion).where(
                DatasetVersion.name == name,
                DatasetVersion.version == version,
            )
        )
        dv = result.scalar_one_or_none()
        if dv is None:
            raise NotFoundError(f"Dataset version '{name}:{version}' not found")
        return dv

    async def list_versions(
        self, db: AsyncSession, name: str
    ) -> List[DatasetVersion]:
        """List all versions of a dataset, newest first."""
        result = await db.execute(
            select(DatasetVersion)
            .where(DatasetVersion.name == name)
            .order_by(DatasetVersion.created_at.desc())
        )
        return list(result.scalars().all())

    async def check_fingerprint_exists(
        self, db: AsyncSession, fingerprint: str
    ) -> Optional[DatasetVersion]:
        """Check if a dataset with this fingerprint already exists."""
        result = await db.execute(
            select(DatasetVersion).where(DatasetVersion.fingerprint == fingerprint)
        )
        return result.scalar_one_or_none()
