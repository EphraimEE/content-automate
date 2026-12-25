from __future__ import annotations

from celery import Celery
from celery.schedules import crontab
from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "content_autopilot",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.generation_tasks", "app.tasks.publishing_tasks"]
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_routes={
        "app.tasks.generation_tasks.*": {"queue": "generation"},
        "app.tasks.publishing_tasks.*": {"queue": "publishing"},
    },
)

celery_app.conf.beat_schedule = {
    "check-scheduled-posts": {
        "task": "app.tasks.publishing_tasks.publish_scheduled_posts",
        "schedule": 60.0,
    }
}
