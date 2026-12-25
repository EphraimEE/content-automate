from __future__ import annotations

import logging
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import ScheduledPost, PostStatus, Platform, Project

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/schedule", tags=["schedule"])

class ScheduleCreate(BaseModel):
    project_id: str
    platform: Platform
    scheduled_at: datetime

class ScheduleBatch(BaseModel):
    project_id: str
    platforms: List[Platform]
    start_date: datetime
    interval_hours: int

class ScheduleUpdate(BaseModel):
    scheduled_at: datetime

class ScheduleResponse(BaseModel):
    id: str
    project_id: str
    platform: Platform
    scheduled_at: datetime
    status: PostStatus
    project_prompt: Optional[str] = None
    platform_post_id: Optional[str] = None
    error_message: Optional[str] = None
    
    model_config = ConfigDict(from_attributes=True)

class CalendarGroup(BaseModel):
    date: str
    posts: List[ScheduleResponse]

class CalendarResponse(BaseModel):
    data: List[CalendarGroup]

class SuggestionRequest(BaseModel):
    platform: Platform
    count: int = 3
    start_date: datetime
    timezone: str = "UTC"

@router.post("/", response_model=ScheduleResponse, status_code=status.HTTP_201_CREATED)
async def schedule_post(schedule_in: ScheduleCreate, db: AsyncSession = Depends(get_db)):
    """Schedule content for publishing."""
    project = await db.get(Project, schedule_in.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    new_post = ScheduledPost(
        project_id=schedule_in.project_id,
        platform=schedule_in.platform,
        scheduled_at=schedule_in.scheduled_at,
        status=PostStatus.QUEUED
    )
    db.add(new_post)
    await db.commit()
    await db.refresh(new_post)
    logger.info(f"Scheduled post {new_post.id} for project {schedule_in.project_id}")
    return ScheduleResponse(
        id=new_post.id,
        project_id=new_post.project_id,
        platform=new_post.platform,
        scheduled_at=new_post.scheduled_at,
        status=new_post.status,
        project_prompt=project.prompt
    )

@router.post("/batch", response_model=List[ScheduleResponse])
async def batch_schedule(batch_in: ScheduleBatch, db: AsyncSession = Depends(get_db)):
    """Batch schedule content for publishing."""
    project = await db.get(Project, batch_in.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    scheduled_posts = []
    current_time = batch_in.start_date
    for platform in batch_in.platforms:
        new_post = ScheduledPost(
            project_id=batch_in.project_id,
            platform=platform,
            scheduled_at=current_time,
            status=PostStatus.QUEUED
        )
        db.add(new_post)
        scheduled_posts.append(new_post)
        current_time += timedelta(hours=batch_in.interval_hours)
        
    await db.commit()
    enriched = []
    for post in scheduled_posts:
        await db.refresh(post)
        enriched.append(ScheduleResponse(
            id=post.id,
            project_id=post.project_id,
            platform=post.platform,
            scheduled_at=post.scheduled_at,
            status=post.status,
            project_prompt=project.prompt
        ))
        
    logger.info(f"Batch scheduled {len(scheduled_posts)} posts for project {batch_in.project_id}")
    return enriched

@router.get("/", response_model=List[ScheduleResponse])
async def get_scheduled_posts(
    platform: Optional[Platform] = None,
    status_filter: Optional[PostStatus] = Query(None, alias="status"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: AsyncSession = Depends(get_db)
):
    """Get all scheduled posts with filters."""
    query = select(ScheduledPost)
    if platform:
        query = query.where(ScheduledPost.platform == platform)
    if status_filter:
        query = query.where(ScheduledPost.status == status_filter)
    if start_date:
        query = query.where(ScheduledPost.scheduled_at >= start_date)
    if end_date:
        query = query.where(ScheduledPost.scheduled_at <= end_date)
        
    query = query.order_by(ScheduledPost.scheduled_at.asc())
    result = await db.execute(query)
    posts = result.scalars().all()

    enriched = []
    for post in posts:
        proj = await db.get(Project, post.project_id)
        enriched.append(ScheduleResponse(
            id=post.id,
            project_id=post.project_id,
            platform=post.platform,
            scheduled_at=post.scheduled_at,
            status=post.status,
            project_prompt=proj.prompt if proj else None
        ))
    return enriched

@router.get("/calendar", response_model=CalendarResponse)
async def get_calendar_view(
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    db: AsyncSession = Depends(get_db)
):
    """Get calendar view data with optional date window."""
    now = datetime.now()
    if not start_date:
        start_date = now - timedelta(days=15)
    if not end_date:
        end_date = now + timedelta(days=45)

    query = select(ScheduledPost).where(
        ScheduledPost.scheduled_at >= start_date,
        ScheduledPost.scheduled_at <= end_date
    ).order_by(ScheduledPost.scheduled_at.asc())
    
    result = await db.execute(query)
    posts = result.scalars().all()
    
    grouped: Dict[str, List[ScheduleResponse]] = {}
    for post in posts:
        proj = await db.get(Project, post.project_id)
        date_str = post.scheduled_at.date().isoformat()
        if date_str not in grouped:
            grouped[date_str] = []
        grouped[date_str].append(ScheduleResponse(
            id=post.id,
            project_id=post.project_id,
            platform=post.platform,
            scheduled_at=post.scheduled_at,
            status=post.status,
            project_prompt=proj.prompt if proj else None
        ))
        
    calendar_data = [CalendarGroup(date=k, posts=v) for k, v in sorted(grouped.items())]
    return CalendarResponse(data=calendar_data)

@router.patch("/{post_id}", response_model=ScheduleResponse)
async def reschedule_post(post_id: str, update_in: ScheduleUpdate, db: AsyncSession = Depends(get_db)):
    """Reschedule a post."""
    post = await db.get(ScheduledPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
        
    post.scheduled_at = update_in.scheduled_at
    post.status = PostStatus.QUEUED
    await db.commit()
    await db.refresh(post)
    logger.info(f"Rescheduled post {post_id}")
    return post

@router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_post(post_id: str, db: AsyncSession = Depends(get_db)):
    """Cancel a scheduled post."""
    post = await db.get(ScheduledPost, post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
        
    await db.delete(post)
    await db.commit()
    logger.info(f"Cancelled post {post_id}")

@router.post("/suggest-times", response_model=List[datetime])
async def suggest_times(req: SuggestionRequest):
    """Get optimal posting time suggestions."""
    # Mocking suggestions logic
    suggestions = []
    current = req.start_date
    for _ in range(req.count):
        current += timedelta(days=1)
        # Suggesting 12 PM in the given date
        suggested = datetime(current.year, current.month, current.day, 12, 0, 0)
        suggestions.append(suggested)
    return suggestions
