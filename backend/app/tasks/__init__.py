"""Celery application and task discovery."""
from celery import Celery
from app.config import settings

celery_app = Celery(
    "modelforge",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_routes={
        "app.tasks.inference_tasks.*": {"queue": "inference"},
        "app.tasks.evaluation_tasks.*": {"queue": "evaluation"},
        "app.tasks.monitoring_tasks.*": {"queue": "monitoring"},
    },
    beat_schedule={
        "periodic-drift-check": {
            "task": "app.tasks.monitoring_tasks.periodic_drift_check",
            "schedule": settings.DRIFT_CHECK_INTERVAL_MINUTES * 60,
        },
    },
)

celery_app.autodiscover_tasks([
    "app.tasks.inference_tasks",
    "app.tasks.evaluation_tasks",
    "app.tasks.monitoring_tasks",
])
