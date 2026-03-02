"""Celery-based batch inference with chunked processing and result aggregation.

Splits large inference requests into chunks, processes them via Celery workers,
and aggregates results. Supports callbacks and priority queuing.
"""
import json
import math
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import structlog

from app.config import settings
from app.core.exceptions import InferenceError, NotFoundError

logger = structlog.get_logger(__name__)


class BatchJob:
    """Represents a batch inference job with its state."""

    def __init__(
        self,
        job_id: str,
        deployment_name: str,
        total_items: int,
        chunk_size: int = 64,
        params: Optional[Dict] = None,
        callback_url: Optional[str] = None,
        priority: int = 5,
    ):
        self.job_id = job_id
        self.deployment_name = deployment_name
        self.total_items = total_items
        self.chunk_size = chunk_size
        self.params = params or {}
        self.callback_url = callback_url
        self.priority = priority

        self.status = "queued"
        self.processed_items = 0
        self.failed_items = 0
        self.results: List[Any] = []
        self.errors: List[Dict] = []
        self.created_at = datetime.now(timezone.utc)
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.results_uri: Optional[str] = None

    @property
    def progress_pct(self) -> float:
        if self.total_items == 0:
            return 100.0
        return (self.processed_items / self.total_items) * 100

    @property
    def is_complete(self) -> bool:
        return self.status in ("completed", "failed")

    @property
    def estimated_remaining_seconds(self) -> Optional[float]:
        if self.started_at is None or self.processed_items == 0:
            return None
        elapsed = (datetime.now(timezone.utc) - self.started_at).total_seconds()
        rate = self.processed_items / max(elapsed, 0.001)
        remaining_items = self.total_items - self.processed_items
        return remaining_items / max(rate, 0.001)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "deployment_name": self.deployment_name,
            "status": self.status,
            "total_items": self.total_items,
            "processed_items": self.processed_items,
            "failed_items": self.failed_items,
            "progress_pct": round(self.progress_pct, 1),
            "results_uri": self.results_uri,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class BatchInferenceProcessor:
    """Processes batch inference jobs by splitting into chunks and aggregating results."""

    def __init__(self, default_chunk_size: int = 64, max_batch_size: int = None):
        self._jobs: Dict[str, BatchJob] = {}
        self._default_chunk_size = default_chunk_size
        self._max_batch_size = max_batch_size or settings.MAX_BATCH_SIZE

    def create_job(
        self,
        deployment_name: str,
        data: List[Any],
        params: Optional[Dict] = None,
        callback_url: Optional[str] = None,
        priority: int = 5,
        chunk_size: Optional[int] = None,
    ) -> BatchJob:
        """Create a new batch inference job.

        Args:
            deployment_name: Name of the deployment to use.
            data: List of input items.
            params: Inference parameters.
            callback_url: URL to POST results when complete.
            priority: Job priority (1=highest, 10=lowest).
            chunk_size: Items per processing chunk.

        Returns:
            The created BatchJob.

        Raises:
            InferenceError: If data exceeds max batch size.
        """
        if len(data) > self._max_batch_size:
            raise InferenceError(
                f"Batch size {len(data)} exceeds maximum {self._max_batch_size}",
                details={"max_batch_size": self._max_batch_size},
            )

        job_id = str(uuid.uuid4())
        job = BatchJob(
            job_id=job_id,
            deployment_name=deployment_name,
            total_items=len(data),
            chunk_size=chunk_size or self._default_chunk_size,
            params=params,
            callback_url=callback_url,
            priority=priority,
        )
        self._jobs[job_id] = job

        logger.info(
            "Batch job created",
            job_id=job_id,
            deployment=deployment_name,
            items=len(data),
        )
        return job

    def get_job(self, job_id: str) -> BatchJob:
        """Get a batch job by ID."""
        job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError(f"Batch job {job_id} not found")
        return job

    def chunk_data(self, data: List[Any], chunk_size: int) -> List[List[Any]]:
        """Split data into chunks of the specified size.

        Args:
            data: Full list of input items.
            chunk_size: Maximum items per chunk.

        Returns:
            List of data chunks.
        """
        chunks = []
        for i in range(0, len(data), chunk_size):
            chunks.append(data[i : i + chunk_size])
        return chunks

    def process_chunk(
        self,
        inference_fn,
        chunk: List[Any],
        params: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Process a single chunk of data through the inference function.

        Args:
            inference_fn: Callable that takes (data, params) and returns predictions.
            chunk: A subset of the batch data.
            params: Inference parameters.

        Returns:
            Dict with "predictions" and "errors" for this chunk.
        """
        start = time.perf_counter()
        predictions = []
        errors = []

        for i, item in enumerate(chunk):
            try:
                if isinstance(item, dict):
                    result = inference_fn(item, params)
                elif isinstance(item, list):
                    arr = np.array([item], dtype=np.float32)
                    result = inference_fn(arr, params)
                else:
                    result = inference_fn(item, params)
                predictions.append(result)
            except Exception as e:
                errors.append({"index": i, "error": str(e)})
                predictions.append(None)

        elapsed_ms = (time.perf_counter() - start) * 1000
        return {
            "predictions": predictions,
            "errors": errors,
            "elapsed_ms": elapsed_ms,
            "processed": len(chunk),
            "failed": len(errors),
        }

    def process_batch(
        self,
        job_id: str,
        data: List[Any],
        inference_fn,
    ) -> BatchJob:
        """Process an entire batch job synchronously (for testing or small batches).

        In production, this would be distributed across Celery workers via chunks.
        """
        job = self.get_job(job_id)
        job.status = "processing"
        job.started_at = datetime.now(timezone.utc)

        chunks = self.chunk_data(data, job.chunk_size)
        all_predictions = []

        for chunk_idx, chunk in enumerate(chunks):
            result = self.process_chunk(inference_fn, chunk, job.params)
            all_predictions.extend(result["predictions"])
            job.processed_items += result["processed"]
            job.failed_items += result["failed"]
            job.errors.extend(result["errors"])

            logger.debug(
                "Chunk processed",
                job_id=job_id,
                chunk=f"{chunk_idx + 1}/{len(chunks)}",
                processed=job.processed_items,
            )

        job.results = all_predictions
        job.status = "completed" if job.failed_items == 0 else "completed_with_errors"
        job.completed_at = datetime.now(timezone.utc)

        logger.info(
            "Batch job completed",
            job_id=job_id,
            total=job.total_items,
            failed=job.failed_items,
        )
        return job

    def estimate_completion_time(
        self, total_items: int, avg_inference_ms: float = 10.0
    ) -> float:
        """Estimate completion time for a batch job in seconds."""
        # Account for overhead (chunking, aggregation, network)
        overhead_factor = 1.2
        return (total_items * avg_inference_ms / 1000.0) * overhead_factor

    def list_jobs(
        self,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """List batch jobs, optionally filtered by status."""
        jobs = list(self._jobs.values())
        if status:
            jobs = [j for j in jobs if j.status == status]
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return [j.to_dict() for j in jobs[:limit]]


# Module-level singleton
_processor: Optional[BatchInferenceProcessor] = None


def get_batch_processor() -> BatchInferenceProcessor:
    """Get or create the global BatchInferenceProcessor."""
    global _processor
    if _processor is None:
        _processor = BatchInferenceProcessor()
    return _processor
