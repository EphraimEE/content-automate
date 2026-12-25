"""Celery async tasks for background processing."""

from app.tasks.celery_app import celery_app
from app.tasks.generation_tasks import (
    run_full_pipeline,
    generate_script_task,
    generate_audio_task,
    assemble_video_task,
)
from app.tasks.publishing_tasks import (
    publish_scheduled_posts,
    publish_to_platform,
)

# Aliases for API routers
run_pipeline_task = run_full_pipeline
generate_video_task = assemble_video_task
publish_task = publish_to_platform

__all__ = [
    "celery_app",
    "run_full_pipeline",
    "run_pipeline_task",
    "generate_script_task",
    "generate_audio_task",
    "assemble_video_task",
    "generate_video_task",
    "publish_scheduled_posts",
    "publish_to_platform",
    "publish_task",
]
