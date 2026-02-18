"""Deployment configuration and response schemas."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class DeploymentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    model_version_id: int
    deployment_type: str = "realtime"
    config: Dict[str, Any] = Field(default_factory=dict)
    replicas: int = Field(default=1, ge=1, le=100)
    min_replicas: int = Field(default=1, ge=1)
    max_replicas: int = Field(default=5, ge=1, le=100)
    cpu_limit: str = "1000m"
    memory_limit: str = "2Gi"
    gpu_count: int = Field(default=0, ge=0)
    shadow_model_version_id: Optional[int] = None
    traffic_split: Optional[Dict[str, float]] = None

    @field_validator("deployment_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        valid = {"realtime", "batch", "shadow", "ab_test"}
        if v not in valid:
            raise ValueError(f"Deployment type must be one of: {', '.join(valid)}")
        return v

    @field_validator("traffic_split")
    @classmethod
    def validate_traffic_split(cls, v: Optional[Dict[str, float]]) -> Optional[Dict[str, float]]:
        if v is not None:
            total = sum(v.values())
            if abs(total - 1.0) > 0.01:
                raise ValueError(f"Traffic split must sum to 1.0, got {total}")
        return v


class DeploymentUpdate(BaseModel):
    status: Optional[str] = None
    replicas: Optional[int] = Field(None, ge=1, le=100)
    config: Optional[Dict[str, Any]] = None
    shadow_model_version_id: Optional[int] = None
    traffic_split: Optional[Dict[str, float]] = None


class DeploymentResponse(BaseModel):
    id: int
    name: str
    model_version_id: int
    status: str
    deployment_type: str
    endpoint_url: Optional[str]
    config: Dict[str, Any]
    replicas: int
    min_replicas: int
    max_replicas: int
    cpu_limit: str
    memory_limit: str
    gpu_count: int
    shadow_model_version_id: Optional[int]
    traffic_split: Optional[Dict[str, float]]
    created_by: Optional[int]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DeploymentListResponse(BaseModel):
    items: List[DeploymentResponse]
    total: int
    page: int
    page_size: int
