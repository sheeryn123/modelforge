"""Custom exception classes and FastAPI exception handlers."""
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request, status
from fastapi.responses import ORJSONResponse


class ModelForgeError(Exception):
    """Base exception for all ModelForge errors."""

    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.details = details or {}
        super().__init__(message)


class NotFoundError(ModelForgeError):
    """Resource not found."""
    pass


class ConflictError(ModelForgeError):
    """Resource already exists or state conflict."""
    pass


class ValidationError(ModelForgeError):
    """Input validation failed."""
    pass


class StorageError(ModelForgeError):
    """Object storage (S3/MinIO) operation failed."""
    pass


class InferenceError(ModelForgeError):
    """Model inference failed."""
    pass


class ModelLoadError(ModelForgeError):
    """Failed to load a model artifact."""
    pass


class DriftDetectionError(ModelForgeError):
    """Drift detection computation failed."""
    pass


class StageTransitionError(ModelForgeError):
    """Invalid model version stage transition."""
    pass


class QuotaExceededError(ModelForgeError):
    """Resource quota exceeded."""
    pass


# ── Exception handlers ───────────────────────────────────────────
async def not_found_handler(request: Request, exc: NotFoundError) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"error": "not_found", "message": exc.message, "details": exc.details},
    )


async def conflict_handler(request: Request, exc: ConflictError) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"error": "conflict", "message": exc.message, "details": exc.details},
    )


async def validation_handler(request: Request, exc: ValidationError) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": "validation_error", "message": exc.message, "details": exc.details},
    )


async def storage_handler(request: Request, exc: StorageError) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"error": "storage_error", "message": exc.message, "details": exc.details},
    )


async def inference_handler(request: Request, exc: InferenceError) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "inference_error", "message": exc.message, "details": exc.details},
    )


async def generic_handler(request: Request, exc: ModelForgeError) -> ORJSONResponse:
    return ORJSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": "internal_error", "message": exc.message, "details": exc.details},
    )


def register_exception_handlers(app) -> None:
    """Attach all custom exception handlers to the FastAPI app."""
    app.add_exception_handler(NotFoundError, not_found_handler)
    app.add_exception_handler(ConflictError, conflict_handler)
    app.add_exception_handler(ValidationError, validation_handler)
    app.add_exception_handler(StorageError, storage_handler)
    app.add_exception_handler(InferenceError, inference_handler)
    app.add_exception_handler(ModelForgeError, generic_handler)
