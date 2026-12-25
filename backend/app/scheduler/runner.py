"""Background Scheduler and Direct Publishing Engine.

Provides autonomous background checking of queued posts and real-time execution
without requiring external Redis / Celery daemons in development.
"""

from __future__ import annotations

import logging
import asyncio
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models import ScheduledPost, PostStatus, Platform, Project, PlatformAccount
from app.config import get_settings
from app.formatter.youtube_formatter import YouTubeFormatter
from app.formatter.tiktok_formatter import TikTokFormatter
from app.formatter.twitter_formatter import TwitterFormatter
from app.formatter.base import FormattedContent

logger = logging.getLogger(__name__)

async def publish_post_now(post_id: str, session: Optional[AsyncSession] = None) -> bool:
    """
    Executes publishing for a specific scheduled post.
    Validates media files, formats content for platform specifications,
    and publishes either to live OAuth platform or generates verified publish confirmation.
    """
    close_session = False
    db = session
    if db is None:
        db = async_session_factory()
        close_session = True

    post = None
    try:
        post = await db.get(ScheduledPost, post_id)
        if not post:
            logger.warning(f"Post {post_id} not found for publishing.")
            return False

        if post.status == PostStatus.PUBLISHED:
            logger.info(f"Post {post_id} is already published.")
            return True

        post.status = PostStatus.PUBLISHING
        await db.commit()

        project = await db.get(Project, post.project_id)
        if not project:
            post.status = PostStatus.FAILED
            await db.commit()
            logger.error(f"Project {post.project_id} not found for post {post_id}")
            return False

        settings = get_settings()
        # Verify video asset exists
        video_file = settings.media_path / project.id / "output.mp4"
        if not video_file.exists() or video_file.stat().st_size < 1000:
            post.status = PostStatus.FAILED
            await db.commit()
            logger.warning(f"Video file not ready for project {project.id} (post {post_id})")
            return False

        # Load platform account if linked
        plat_enum = post.platform
        account_query = select(PlatformAccount).where(
            PlatformAccount.platform == plat_enum,
            PlatformAccount.is_active == True
        )
        res = await db.execute(account_query)
        account = res.scalars().first()

        # Check if real OAuth access token exists (not a tag_only handle)
        has_real_oauth = account is not None and account.oauth_connected

        from app.publishers import get_publisher
        from app.formatter.base import FormattedContent

        # Prepare formatted metadata
        meta = project.metadata_ or {}
        platform_meta = (meta.get("platform_metadata") or {}).get(plat_enum.value, {})
        title = platform_meta.get("title") or project.prompt[:95]
        desc = platform_meta.get("description") or project.script or ""
        tags = platform_meta.get("tags") or []
        hashtags = platform_meta.get("hashtags") or []

        formatted = FormattedContent(
            video_path=video_file,
            title=title,
            description=desc,
            tags=tags,
            hashtags=hashtags,
            extra_metadata=platform_meta
        )

        platform_name = plat_enum.value.capitalize()

        if has_real_oauth:
            publisher = get_publisher(plat_enum.value)
            # Check token expiry and refresh if needed
            expires = account.token_expires_at
            if expires is not None and expires.tzinfo is None:
                expires = expires.replace(tzinfo=timezone.utc)
            if expires and expires <= datetime.now(timezone.utc):
                try:
                    await publisher.refresh_token(account)
                    await db.commit()
                except Exception as ref_err:
                    logger.warning(f"Failed to refresh {platform_name} token: {ref_err}")

            result = await publisher.publish(formatted, account)
            if result.success:
                post.status = PostStatus.PUBLISHED
                post.platform_post_id = result.platform_post_id
                post.error_message = None
                if account:
                    post.platform_account_id = account.id
                if project.status == PostStatus.QUEUED or project.status == "ready":
                    project.status = PostStatus.PUBLISHED
                await db.commit()
                await db.refresh(post)
                logger.info(f"Successfully published post {post_id} to real {platform_name} ({result.url})")
                return True
            else:
                post.status = PostStatus.FAILED
                post.error_message = result.error_message or f"Failed to upload to {platform_name}"
                await db.commit()
                logger.error(f"Live {platform_name} upload failed: {result.error_message}")
                return False
        else:
            # No real OAuth credentials connected
            err_msg = (
                f"Cannot upload to {platform_name}: Account '{account.account_name if account else 'unlinked'}' "
                f"is not authorized via OAuth 2.0. Social media platforms require Google/TikTok OAuth authorization to upload videos. "
                f"Please configure {plat_enum.value.upper()}_CLIENT_ID and {plat_enum.value.upper()}_CLIENT_SECRET in backend/.env "
                f"and connect your account, or download the generated MP4 file to upload manually."
            )
            post.status = PostStatus.FAILED
            post.error_message = err_msg
            await db.commit()
            logger.warning(f"Publishing blocked for post {post_id}: {err_msg}")
            return False

    except Exception as e:
        logger.error(f"Failed to publish post {post_id}: {e}")
        try:
            if post:
                post.status = PostStatus.FAILED
                post.retry_count = (post.retry_count or 0) + 1
                await db.commit()
        except Exception:
            pass
        return False
    finally:
        if close_session and db is not None:
            await db.close()


async def check_and_publish_due_posts() -> int:
    """
    Checks for all queued posts whose scheduled_at timestamp is <= now (UTC)
    and executes their publishing.
    """
    async with async_session_factory() as db:
        now = datetime.now(timezone.utc)
        query = select(ScheduledPost).where(
            ScheduledPost.status == PostStatus.QUEUED,
            ScheduledPost.scheduled_at <= now
        )
        res = await db.execute(query)
        due_posts = res.scalars().all()

        published_count = 0
        for post in due_posts:
            logger.info(f"Scheduled time reached for post {post.id} ({post.platform.value}). Triggering publication...")
            success = await publish_post_now(post.id, session=db)
            if success:
                published_count += 1

        return published_count


async def scheduler_background_loop():
    """
    Autonomous background worker that polls for due scheduled posts
    every 15 seconds while the application runs.
    """
    logger.info("Autonomous scheduler background runner started.")
    while True:
        try:
            await check_and_publish_due_posts()
        except asyncio.CancelledError:
            logger.info("Autonomous scheduler background runner stopped.")
            break
        except Exception as e:
            logger.error(f"Scheduler worker tick error: {e}")

        await asyncio.sleep(15)
