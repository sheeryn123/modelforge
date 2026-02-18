"""Model registry schemas: RegisteredModel and ModelVersion."""
from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


class ModelCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    framework: Optional[str] = None
    task_type: Optional[str] = None
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v.replace("-", "").replace("_", "").replace(".", "").isalnum():
            raise ValueError("Model name must be alphanumeric with dashes, underscores, or dots")
        return v

    @field_validator("framework")
    @classmethod
    def validate_framework(cls, v: Optional[str]) -> Optional[str]:
        valid = {"pytorch", "onnx", "sklearn", "tensorflow", "xgboost", "lightgbm", "custom", None}
        if v is not None and v.lower() not in valid:
            raise ValueError(f"Framework must be one of: {', '.join(str(f) for f in valid if f)}")
        return v.lower() if v else v


class ModelUpdate(BaseModel):
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    task_type: Optional[str] = None
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None


class ModelResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    owner_id: Optional[int]
    tags: List[str]
    framework: Optional[str]
    task_type: Optional[str]
    input_schema: Optional[Dict[str, Any]]
    output_schema: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    version_count: int = 0

    model_config = {"from_attributes": True}


class ModelListResponse(BaseModel):
    items: List[ModelResponse]
    total: int
    page: int
    page_size: int


class VersionCreate(BaseModel):
    version: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = None
    framework: str
    framework_version: Optional[str] = None
    runtime_dependencies: Dict[str, str] = Field(default_factory=dict)
    input_schema: Optional[Dict[str, Any]] = None
    output_schema: Optional[Dict[str, Any]] = None
    metrics: Dict[str, float] = Field(default_factory=dict)
    params: Dict[str, Any] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)
    run_id: Optional[int] = None

    @field_validator("version")
    @classmethod
    def validate_version(cls, v: str) -> str:
        # Accept semantic versions like 1.0.0 or custom labels
        parts = v.split(".")
        if len(parts) == 3:
            try:
                [int(p) for p in parts]
                return v
            except ValueError:
                pass
        if not v.replace("-", "").replace("_", "").replace(".", "").isalnum():
            raise ValueError("Version must be semver (e.g., 1.0.0) or alphanumeric label")
        return v


class VersionResponse(BaseModel):
    id: int
    model_id: int
    version: str
    stage: str
    description: Optional[str]
    artifact_uri: str
    artifact_size_bytes: Optional[int]
    checksum_sha256: Optional[str]
    framework: str
    framework_version: Optional[str]
    runtime_dependencies: Dict[str, str]
    input_schema: Optional[Dict[str, Any]]
    output_schema: Optional[Dict[str, Any]]
    metrics: Dict[str, float]
    params: Dict[str, Any]
    tags: List[str]
    run_id: Optional[int]
    created_by: Optional[int]
    created_at: datetime

    model_config = {"from_attributes": True}


class StageTransitionRequest(BaseModel):
    new_stage: str = Field(..., description="Target stage: staging, production, archived, development")

    @field_validator("new_stage")
    @classmethod
    def validate_stage(cls, v: str) -> str:
        valid = {"development", "staging", "production", "archived"}
        if v not in valid:
            raise ValueError(f"Stage must be one of: {', '.join(valid)}")
        return v


class VersionListResponse(BaseModel):
    items: List[VersionResponse]
    total: int
