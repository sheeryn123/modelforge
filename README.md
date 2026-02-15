# ModelForge

An end-to-end ML platform for model registry, experiment tracking, deployment, serving, and monitoring. Built with FastAPI, React, PostgreSQL, Redis, MinIO, and Celery.

## Architecture

```
frontend/       React 18 SPA (Tailwind CSS, Zustand, Recharts)
backend/        FastAPI async API server
  app/
    api/        REST endpoints (auth, models, experiments, deployments, inference, monitoring)
    core/       Security, API keys, exception handlers
    models/     SQLAlchemy ORM models (User, Model, Experiment, Deployment, Alert)
    schemas/    Pydantic request/response schemas
    registry/   Model store, version manager, serializer, metadata
    experiments/ Experiment tracker, run comparator, dataset versioning
    serving/    Inference engine, model cache, batch inference, input validation
    evaluation/ A/B testing, shadow deployments, evaluator
    monitoring/ Drift detection, performance tracking, feature monitoring, alerting
    services/   Business logic layer
    tasks/      Celery async tasks (evaluation, monitoring, inference)
  tests/        Pytest test suite
  alembic/      Database migrations
```

## Features

- **Model Registry** -- Register, version, and manage ML models with semantic versioning and stage transitions (development, staging, production, archived)
- **Experiment Tracking** -- Log runs, parameters, and metrics; compare experiments side-by-side with metric history
- **Model Serving** -- Real-time and batch inference with automatic model caching, input validation, and output processing
- **Deployment Management** -- Deploy model versions with configurable resource limits, auto-scaling, and health checks
- **A/B Testing** -- Run controlled experiments across model variants with traffic splitting
- **Monitoring** -- Detect data drift, track prediction performance over time, and receive alerts on anomalies
- **Dashboard** -- At-a-glance stats, recent models, deployment status, and drift summaries

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Node.js 18+ (for local frontend development)
- Python 3.11+ (for local backend development)

### Run with Docker Compose

```bash
# Clone and enter the project
cd modelforge

# Copy environment variables
cp .env.example .env

# Start all services
docker compose up -d

# Services available at:
#   Frontend:  http://localhost:3000
#   Backend:   http://localhost:8000
#   API Docs:  http://localhost:8000/docs
#   MinIO UI:  http://localhost:9001
```

### Local Development

```bash
# Backend
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm start
```

### Running Tests

```bash
cd backend
pytest tests/ -v --tb=short
```

## Environment Variables

See `.env.example` for the full list. Key variables:

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://modelforge:modelforge@postgres:5432/modelforge` |
| `REDIS_URL` | Redis connection string | `redis://redis:6379/0` |
| `S3_ENDPOINT` | MinIO/S3 endpoint | `http://minio:9000` |
| `SECRET_KEY` | App secret for signing | `change-me-...` |
| `JWT_SECRET_KEY` | JWT signing key | `change-me-jwt-secret` |

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Tailwind CSS, Zustand, Recharts, Axios |
| Backend | FastAPI, SQLAlchemy 2.0 (async), Pydantic v2, structlog |
| Database | PostgreSQL 16 |
| Cache / Queue | Redis 7, Celery |
| Object Storage | MinIO (S3-compatible) |
| Infrastructure | Docker, Docker Compose, Nginx |

## API Endpoints

| Group | Prefix | Description |
|---|---|---|
| Auth | `/api/v1/auth` | Login, register, token refresh, API keys |
| Models | `/api/v1/models` | CRUD models, versions, stage transitions |
| Experiments | `/api/v1/experiments` | Manage experiments, runs, metrics, params |
| Deployments | `/api/v1/deployments` | Create, activate, delete deployments |
| Inference | `/api/v1/inference` | Real-time and batch predictions |
| Monitoring | `/api/v1/monitoring` | Drift, performance, alerts |
| Dashboard | `/api/v1/dashboard` | Aggregated stats and summaries |

## License

MIT
