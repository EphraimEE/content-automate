from __future__ import annotations

import logging
from celery import shared_task
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import get_settings
from app.models import Project, ProjectStatus
from app.engine import (
    ScriptGenerator,
    TTSEngine,
    MediaFetcher,
    SubtitleGenerator,
    VideoAssembler,
)
from app.formatter import get_formatter

logger = logging.getLogger(__name__)
settings = get_settings()

# Sync DB setup for Celery workers
sync_url = (
    settings.database_url
    .replace("postgresql+asyncpg", "postgresql")
    .replace("sqlite+aiosqlite", "sqlite")
)
sync_engine = create_engine(sync_url)
SyncSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=sync_engine)

def get_sync_db():
    db = SyncSessionLocal()
    try:
        yield db
    finally:
        db.close()

def update_project_status(db, project_id: str, status: ProjectStatus, error_message: str = None):
    project = db.query(Project).filter(Project.id == project_id).first()
    if project:
        project.status = status
        if error_message:
            project.error_message = error_message
        db.commit()

@shared_task(bind=True, max_retries=3)
def run_full_pipeline(self, project_id: str):
    """
    Orchestrates the entire content generation pipeline for a project.
    Updates the project status at each step and handles errors.
    """
    db = next(get_sync_db())
    try:
        logger.info(f"Starting full pipeline for project {project_id}")
        
        # 1. Scripting
        update_project_status(db, project_id, ProjectStatus.SCRIPTING)
        script_generator = ScriptGenerator()
        script = script_generator.generate(project_id)
        
        # 2. TTS
        update_project_status(db, project_id, ProjectStatus.GENERATING_AUDIO)
        tts_engine = TTSEngine()
        audio_path = tts_engine.generate(project_id, script)
        
        # 3. Media Fetching
        update_project_status(db, project_id, ProjectStatus.FETCHING_MEDIA)
        media_fetcher = MediaFetcher()
        media_assets = media_fetcher.fetch(project_id, script)
        
        # 4. Assembly
        update_project_status(db, project_id, ProjectStatus.ASSEMBLING)
        subtitle_gen = SubtitleGenerator()
        subtitles = subtitle_gen.generate(project_id, audio_path)
        assembler = VideoAssembler()
        video_path = assembler.assemble(project_id, media_assets, audio_path, subtitles)
        
        # 5. Formatting
        update_project_status(db, project_id, ProjectStatus.FORMATTING)
        # Assuming formatting applies per platform in the project settings
        # formatter = get_formatter(target_platform)
        # formatted_video = formatter.format(video_path)
        
        # 6. Ready
        update_project_status(db, project_id, ProjectStatus.READY)
        logger.info(f"Pipeline completed successfully for project {project_id}")
        return {"status": "success", "project_id": project_id}
        
    except Exception as exc:
        logger.error(f"Pipeline failed for project {project_id}: {exc}")
        update_project_status(db, project_id, ProjectStatus.FAILED, str(exc))
        raise self.retry(exc=exc, countdown=60)

@shared_task(bind=True, max_retries=3)
def generate_script_task(self, project_id: str):
    """Executes the script generation step for a project."""
    db = next(get_sync_db())
    try:
        update_project_status(db, project_id, ProjectStatus.SCRIPTING)
        script_generator = ScriptGenerator()
        script = script_generator.generate(project_id)
        return {"status": "success", "script": script}
    except Exception as exc:
        update_project_status(db, project_id, ProjectStatus.FAILED, str(exc))
        raise self.retry(exc=exc, countdown=60)

@shared_task(bind=True, max_retries=3)
def generate_audio_task(self, project_id: str, script: str):
    """Executes the text-to-speech generation step for a project."""
    db = next(get_sync_db())
    try:
        update_project_status(db, project_id, ProjectStatus.GENERATING_AUDIO)
        tts_engine = TTSEngine()
        audio_path = tts_engine.generate(project_id, script)
        return {"status": "success", "audio_path": audio_path}
    except Exception as exc:
        update_project_status(db, project_id, ProjectStatus.FAILED, str(exc))
        raise self.retry(exc=exc, countdown=60)

@shared_task(bind=True, max_retries=3)
def assemble_video_task(self, project_id: str):
    """Executes the video assembly step for a project."""
    db = next(get_sync_db())
    try:
        update_project_status(db, project_id, ProjectStatus.ASSEMBLING)
        assembler = VideoAssembler()
        video_path = assembler.assemble(project_id, [], "", "") # Placeholders for actual data from DB
        return {"status": "success", "video_path": video_path}
    except Exception as exc:
        update_project_status(db, project_id, ProjectStatus.FAILED, str(exc))
        raise self.retry(exc=exc, countdown=60)
