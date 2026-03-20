"""FastAPI application entry point for ModelForge."""
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse

from app.config import settings
from app.database import close_db, init_db

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Startup and shutdown lifecycle hooks."""
    logger.info("Starting ModelForge", env=settings.APP_ENV, version=settings.API_VERSION)
    # On startup: nothing heavy — Alembic handles migrations
    yield
    # On shutdown: clean up DB pool
    await close_db()
    logger.info("ModelForge shutdown complete")


app = FastAPI(
    title="ModelForge",
    description="ML Model Registry, Experiment Tracking, and Serving Platform",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    default_response_class=ORJSONResponse,
    lifespan=lifespan,
)

# ── CORS ─────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request timing middleware ────────────────────────────────────
@app.middleware("http")
async def add_timing_header(request: Request, call_next) -> Response:
    start = time.perf_counter()
    response: Response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed_ms:.2f}"
    return response


# ── Health check ─────────────────────────────────────────────────
@app.get("/health", tags=["system"])
async def health_check():
    return {"status": "healthy", "service": "modelforge", "version": "0.1.0"}


@app.get("/", tags=["system"])
async def root():
    return {
        "service": "ModelForge",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health",
    }


# ── Register API routers ────────────────────────────────────────
from app.api.auth import router as auth_router  # noqa: E402
from app.api.models import router as models_router  # noqa: E402
from app.api.versions import router as versions_router  # noqa: E402
from app.api.experiments import router as experiments_router  # noqa: E402
from app.api.deployments import router as deployments_router  # noqa: E402
from app.api.inference import router as inference_router  # noqa: E402
from app.api.monitoring import router as monitoring_router  # noqa: E402
from app.api.dashboard import router as dashboard_router  # noqa: E402

prefix = settings.api_prefix

app.include_router(auth_router, prefix=f"{prefix}/auth", tags=["auth"])
app.include_router(models_router, prefix=f"{prefix}/models", tags=["models"])
app.include_router(versions_router, prefix=f"{prefix}/models", tags=["versions"])
app.include_router(experiments_router, prefix=f"{prefix}/experiments", tags=["experiments"])
app.include_router(deployments_router, prefix=f"{prefix}/deployments", tags=["deployments"])
app.include_router(inference_router, prefix=f"{prefix}/inference", tags=["inference"])
app.include_router(monitoring_router, prefix=f"{prefix}/monitoring", tags=["monitoring"])
app.include_router(dashboard_router, prefix=f"{prefix}/dashboard", tags=["dashboard"])
