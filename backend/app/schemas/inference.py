"""Inference request/response schemas."""
from datetime import datetime
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field


class InferenceRequest(BaseModel):
    """Single inference request payload."""
    data: Union[List[List[float]], List[Dict[str, Any]], Dict[str, Any]] ] = Field(
        ..., description="Input features as array of arrays, array of dicts, or single dict"
    )
    params: Dict[str, Any] = Field(
        default_factory=dict,
        description="Optional inference parameters (e.g., temperature, top_k)"
    )
    request_id: Optional[str] = Field(
        None, description="Client-provided request ID for tracking"
    )


class InferenceResponse(BaseModel):
    """Single inference response."""
    request_id: str
    predictions: Union[List[Any], Dict[str, Any]]
    model_name: str
    model_version: str
    latency_ms: float
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BatchInferenceRequest(BaseModel):
    """Batch inference request, processed asynchronously."""
    deployment_name: str
    data: List[Union[List[float], Dict[str, Any]]]
    params: Dict[str, Any] = Field(default_factory=dict)
    callback_url: Optional[str] = None
    priority: int = Field(default=5, ge=1, le=10)


class BatchInferenceResponse(BaseModel):
    """Batch inference job acknowledgment."""
    job_id: str
    status: str = "queued"
    total_items: int
    estimated_completion_seconds: Optional[float] = None


class BatchJobStatus(BaseModel):
    """Status of an async batch inference job."""
    job_id: str
    status: str
    total_items: int
    processed_items: int
    failed_items: int
    results_uri: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class InferenceLogResponse(BaseModel):
    """Logged inference for monitoring."""
    id: int
    deployment_id: int
    model_version_id: int
    request_id: str
    latency_ms: Optional[float]
    status_code: Optional[int]
    error_message: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class InferenceLogListResponse(BaseModel):
    items: List[InferenceLogResponse]
    total: int
    page: int
    page_size: int
