from __future__ import annotations

import logging
from datetime import datetime, timezone
from celery import shared_task
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import get_settings
from app.models import ScheduledPost, PostStatus, PlatformAccount, Project
from app.publishers import get_publisher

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

@shared_task(bind=True)
def publish_scheduled_posts(self):
    """
    Periodic task that queries for due ScheduledPosts and enqueues publish tasks.
    """
    db = next(get_sync_db())
    now = datetime.now(timezone.utc)
    try:
        due_posts = db.query(ScheduledPost).filter(
            ScheduledPost.scheduled_at <= now,
            ScheduledPost.status == PostStatus.QUEUED
        ).all()
        
        for post in due_posts:
            logger.info(f"Enqueuing publish task for post {post.id}")
            publish_to_platform.delay(post.id)
    except Exception as exc:
        logger.error(f"Error checking scheduled posts: {exc}")
        raise

@shared_task(bind=True, max_retries=5)
def publish_to_platform(self, scheduled_post_id: int):
    """
    Publishes a single post to its target platform.
    """
    import asyncio
    from app.formatter.base import FormattedContent
    from pathlib import Path

    db = next(get_sync_db())
    try:
        post = db.query(ScheduledPost).filter(ScheduledPost.id == scheduled_post_id).first()
        if not post or post.status != PostStatus.QUEUED:
            logger.warning(f"Post {scheduled_post_id} not found or not queued.")
            return

        project = post.project
        account = db.query(PlatformAccount).filter(PlatformAccount.id == post.platform_account_id).first()
        
        if not project or not account:
            raise ValueError(f"Project or Account not found for post {scheduled_post_id}")
            
        publisher = get_publisher(post.platform, account)
        
        # Check and refresh token if expired
        if account.token_expires_at and account.token_expires_at <= datetime.now(timezone.utc):
            success = asyncio.run(publisher.refresh_token(account))
            if success:
                db.commit()
            else:
                logger.warning(f"Failed to refresh token for account {account.id}")
            
        # Construct FormattedContent
        base_dir = Path(settings.media_dir).parent  # media_path
        # project.video_path is typically something like "/media/<id>/output.mp4"
        # We need the absolute file system path
        if not project.video_path:
            raise ValueError("Project has no video_path")
            
        video_file_name = project.video_path.split("/")[-1]
        video_abs_path = settings.media_path / project.id / video_file_name
        
        metadata = project.metadata_ or {}
        platform_meta = metadata.get("platform_metadata", {}).get(post.platform, {})
        
        content = FormattedContent(
            video_path=video_abs_path,
            title=platform_meta.get("title", project.prompt[:50]),
            description=platform_meta.get("description", project.script[:200] if project.script else ""),
            tags=platform_meta.get("tags", []),
            hashtags=platform_meta.get("hashtags", []),
            extra_metadata=platform_meta
        )

        publish_result = asyncio.run(publisher.publish(content, account))
        
        if publish_result.success:
            post.status = PostStatus.PUBLISHED
            post.platform_post_id = publish_result.platform_post_id
            db.commit()
            logger.info(f"Successfully published post {scheduled_post_id}")
        else:
            raise Exception(f"Publishing failed: {publish_result.error_message}")
        
    except Exception as exc:
        logger.error(f"Failed to publish post {scheduled_post_id}: {exc}")
        post = db.query(ScheduledPost).filter(ScheduledPost.id == scheduled_post_id).first()
        if post:
            post.retry_count = (post.retry_count or 0) + 1
            if post.retry_count >= self.max_retries:
                post.status = PostStatus.FAILED
            db.commit()
        
        countdown = 2 ** self.request.retries * 60  # Exponential backoff in minutes
        raise self.retry(exc=exc, countdown=countdown)
