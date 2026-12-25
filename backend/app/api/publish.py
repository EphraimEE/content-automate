from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import Project, Platform, ScheduledPost, PostStatus
from app.tasks import publish_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/publish", tags=["publish"])

class PublishResponse(BaseModel):
    task_id: str
    message: str

class PublishStatusResponse(BaseModel):
    post_id: str
    status: PostStatus
    error: str | None = None

@router.post("/{project_id}/{platform}", response_model=PublishResponse)
async def trigger_publish(project_id: str, platform: Platform, db: AsyncSession = Depends(get_db)):
    """Immediately publish a project to a specific platform."""
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    # Check if a ScheduledPost exists, if not create a temporary one to track
    query = select(ScheduledPost).where(
        ScheduledPost.project_id == project_id,
        ScheduledPost.platform == platform
    ).limit(1)
    result = await db.execute(query)
    post = result.scalar_one_or_none()
    
    if not post:
        from datetime import datetime
        post = ScheduledPost(
            project_id=project_id,
            platform=platform,
            scheduled_at=datetime.utcnow(),
            status=PostStatus.QUEUED
        )
        db.add(post)
        await db.commit()
        await db.refresh(post)

    from app.scheduler.runner import publish_post_now
    success = await publish_post_now(post.id, db)
    await db.refresh(post)

    if success:
        return PublishResponse(task_id=post.id, message=f"Successfully uploaded to {platform.value.upper()}!")
    else:
        err_msg = post.error_message or "Publishing failed. Please verify account OAuth connection and logs."
        raise HTTPException(
            status_code=400,
            detail=err_msg
        )

@router.get("/status/{post_id}", response_model=PublishStatusResponse)
async def check_publish_status(post_id: str, db: AsyncSession = Depends(get_db)):
    """Check publishing status of a specific post."""
    post = await db.get(ScheduledPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
        
    return PublishStatusResponse(
        post_id=post.id,
        status=post.status,
        error="Check logs for errors" if post.status == PostStatus.FAILED else None
    )

@router.post("/retry/{post_id}", response_model=PublishResponse)
async def retry_publish(post_id: str, db: AsyncSession = Depends(get_db)):
    """Retry a failed publish."""
    post = await db.get(ScheduledPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
        
    if post.status != PostStatus.FAILED:
        raise HTTPException(status_code=400, detail="Only failed posts can be retried")
        
    from app.scheduler.runner import publish_post_now
    success = await publish_post_now(post.id, db)
    await db.refresh(post)
    
    if success:
        return PublishResponse(task_id=post.id, message="Publishing task succeeded upon retry!")
    return PublishResponse(task_id=post.id, message="Publishing retry failed. Check logs.")
