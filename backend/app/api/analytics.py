from __future__ import annotations

import logging
from typing import List, Dict, Any
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db
from app.models import Project, ProjectStatus, ScheduledPost, PostStatus, Platform

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analytics", tags=["analytics"])

class OverviewResponse(BaseModel):
    total_projects: int
    projects_by_status: Dict[str, int]
    upcoming_posts: int

class ProjectStatsResponse(BaseModel):
    project_id: str
    published_platforms: List[Platform]
    scheduled_count: int

class PublishingHistoryResponse(BaseModel):
    total_posts: int
    success_rate: float
    recent_posts: List[Dict[str, Any]]

@router.get("/overview", response_model=OverviewResponse)
async def get_overview(db: AsyncSession = Depends(get_db)):
    """Dashboard overview."""
    total_projects = await db.scalar(select(func.count(Project.id)))
    
    status_counts_result = await db.execute(
        select(Project.status, func.count(Project.id)).group_by(Project.status)
    )
    projects_by_status = {status.value: count for status, count in status_counts_result.all()}
    
    upcoming_posts = await db.scalar(
        select(func.count(ScheduledPost.id)).where(ScheduledPost.status == PostStatus.QUEUED)
    )
    
    return OverviewResponse(
        total_projects=total_projects or 0,
        projects_by_status=projects_by_status,
        upcoming_posts=upcoming_posts or 0
    )

@router.get("/projects/{project_id}/stats", response_model=ProjectStatsResponse)
async def get_project_stats(project_id: str, db: AsyncSession = Depends(get_db)):
    """Per-project stats."""
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
        
    scheduled_posts = await db.execute(
        select(ScheduledPost).where(ScheduledPost.project_id == project_id)
    )
    posts = scheduled_posts.scalars().all()
    
    published_platforms = [post.platform for post in posts if post.status == PostStatus.PUBLISHED]
    scheduled_count = sum(1 for post in posts if post.status == PostStatus.SCHEDULED)
    
    return ProjectStatsResponse(
        project_id=project_id,
        published_platforms=list(set(published_platforms)),
        scheduled_count=scheduled_count
    )

@router.get("/publishing-history", response_model=PublishingHistoryResponse)
async def get_publishing_history(db: AsyncSession = Depends(get_db)):
    """Recent publishing history with success/failure rates."""
    result = await db.execute(
        select(ScheduledPost).order_by(ScheduledPost.scheduled_at.desc()).limit(50)
    )
    posts = result.scalars().all()
    
    total = len(posts)
    successes = sum(1 for p in posts if p.status == PostStatus.PUBLISHED)
    success_rate = (successes / total * 100.0) if total > 0 else 0.0
    
    recent = []
    for p in posts:
        recent.append({
            "id": p.id,
            "project_id": p.project_id,
            "platform": p.platform.value,
            "status": p.status.value,
            "scheduled_at": p.scheduled_at.isoformat()
        })
        
    return PublishingHistoryResponse(
        total_posts=total,
        success_rate=success_rate,
        recent_posts=recent
    )
