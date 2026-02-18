"""Experiment and run tracking schemas."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ExperimentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list)


class ExperimentUpdate(BaseModel):
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    lifecycle_stage: Optional[str] = None


class ExperimentResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    owner_id: Optional[int]
    tags: List[str]
    lifecycle_stage: str
    created_at: datetime
    updated_at: datetime
    run_count: int = 0

    model_config = {"from_attributes": True}


class ExperimentListResponse(BaseModel):
    items: List[ExperimentResponse]
    total: int
    page: int
    page_size: int


class RunCreate(BaseModel):
    name: Optional[str] = None
    source_type: Optional[str] = None
    source_name: Optional[str] = None
    git_commit: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    params: Dict[str, str] = Field(default_factory=dict)
    dataset_version_id: Optional[int] = None


class RunUpdate(BaseModel):
    status: Optional[str] = None
    name: Optional[str] = None
    tags: Optional[List[str]] = None


class MetricLog(BaseModel):
    key: str = Field(..., min_length=1, max_length=255)
    value: float
    step: int = 0


class MetricBatchLog(BaseModel):
    metrics: List[MetricLog]


class ParamLog(BaseModel):
    key: str = Field(..., min_length=1, max_length=255)
    value: str = Field(..., max_length=1000)


class ParamBatchLog(BaseModel):
    params: List[ParamLog]


class RunMetricResponse(BaseModel):
    id: int
    key: str
    value: float
    step: int
    timestamp: datetime

    model_config = {"from_attributes": True}


class RunParamResponse(BaseModel):
    id: int
    key: str
    value: str

    model_config = {"from_attributes": True}


class RunArtifactResponse(BaseModel):
    id: int
    name: str
    artifact_uri: str
    artifact_type: Optional[str]
    size_bytes: Optional[int]
    checksum: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class RunResponse(BaseModel):
    id: int
    run_uuid: str
    experiment_id: int
    name: Optional[str]
    status: str
    start_time: datetime
    end_time: Optional[datetime]
    duration_seconds: Optional[float]
    source_type: Optional[str]
    source_name: Optional[str]
    git_commit: Optional[str]
    user_id: Optional[int]
    tags: List[str]
    system_info: Dict[str, Any]
    dataset_version_id: Optional[int]
    created_at: datetime
    metrics: List[RunMetricResponse] = []
    params: List[RunParamResponse] = []
    artifacts: List[RunArtifactResponse] = []

    model_config = {"from_attributes": True}


class RunListResponse(BaseModel):
    items: List[RunResponse]
    total: int
    page: int
    page_size: int


class RunComparisonRequest(BaseModel):
    run_ids: List[int] = Field(..., min_length=2, max_length=20)
    metric_keys: Optional[List[str]] = None


class RunComparisonResponse(BaseModel):
    runs: List[RunResponse]
    metric_comparison: Dict[str, Dict[str, Any]]
    param_comparison: Dict[str, Dict[str, str]]
    best_run: Optional[Dict[str, Any]] = None


class DatasetVersionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    version: str = Field(..., min_length=1, max_length=50)
    source_uri: Optional[str] = None
    parent_version_id: Optional[int] = None


class DatasetVersionResponse(BaseModel):
    id: int
    name: str
    version: str
    fingerprint: str
    row_count: Optional[int]
    column_count: Optional[int]
    schema_: Optional[Dict[str, Any]]
    statistics: Optional[Dict[str, Any]]
    source_uri: Optional[str]
    parent_version_id: Optional[int]
    diff_summary: Optional[Dict[str, Any]]
    created_at: datetime

    model_config = {"from_attributes": True}
