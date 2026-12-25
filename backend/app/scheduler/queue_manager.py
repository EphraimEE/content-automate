from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models import ScheduledPost, Platform, PostStatus

logger = logging.getLogger(__name__)

class QueueManager:
    """Manages the scheduling and queuing of posts using async DB session."""
    
    def __init__(self, db: AsyncSession):
        self.db = db

    async def schedule_post(self, project_id: str, platform: Platform, account_id: str, scheduled_at: datetime) -> ScheduledPost:
        """Schedules a single post for a specific platform."""
        post = ScheduledPost(
            project_id=project_id,
            platform=platform,
            platform_account_id=account_id,
            scheduled_at=scheduled_at,
            status=PostStatus.QUEUED
        )
        self.db.add(post)
        await self.db.commit()
        await self.db.refresh(post)
        return post

    async def batch_schedule(
        self, 
        project_id: str, 
        platforms: List[Platform], 
        account_ids: Dict[Platform, str],
        start_date: datetime, 
        interval_hours: int
    ) -> List[ScheduledPost]:
        """Schedules the same content across multiple platforms with staggered times."""
        posts = []
        current_time = start_date
        
        for platform in platforms:
            if platform in account_ids:
                post = ScheduledPost(
                    project_id=project_id,
                    platform=platform,
                    platform_account_id=account_ids[platform],
                    scheduled_at=current_time,
                    status=PostStatus.QUEUED
                )
                self.db.add(post)
                posts.append(post)
                current_time += timedelta(hours=interval_hours)
                
        await self.db.commit()
        for post in posts:
            await self.db.refresh(post)
        return posts

    async def get_queue(
        self, 
        status: Optional[PostStatus] = None, 
        platform: Optional[Platform] = None, 
        date_range: Optional[tuple[datetime, datetime]] = None
    ) -> List[ScheduledPost]:
        """Returns filtered list of scheduled posts."""
        query = select(ScheduledPost)
        if status:
            query = query.filter(ScheduledPost.status == status)
        if platform:
            query = query.filter(ScheduledPost.platform == platform)
        if date_range:
            query = query.filter(
                ScheduledPost.scheduled_at >= date_range[0], 
                ScheduledPost.scheduled_at <= date_range[1]
            )
            
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def cancel_post(self, scheduled_post_id: str) -> bool:
        """Cancels a queued post."""
        result = await self.db.execute(select(ScheduledPost).filter(ScheduledPost.id == scheduled_post_id))
        post = result.scalars().first()
        if post and post.status == PostStatus.QUEUED:
            post.status = PostStatus.CANCELLED
            await self.db.commit()
            return True
        return False

    async def reschedule_post(self, scheduled_post_id: str, new_time: datetime) -> Optional[ScheduledPost]:
        """Updates schedule time of a queued or failed post."""
        result = await self.db.execute(select(ScheduledPost).filter(ScheduledPost.id == scheduled_post_id))
        post = result.scalars().first()
        if post and post.status in [PostStatus.QUEUED, PostStatus.FAILED]:
            post.scheduled_at = new_time
            post.status = PostStatus.QUEUED
            await self.db.commit()
            await self.db.refresh(post)
            return post
        return None

    async def get_calendar_data(self, start_date: datetime, end_date: datetime) -> Dict[str, List[ScheduledPost]]:
        """Returns posts grouped by date for calendar view."""
        query = select(ScheduledPost).filter(
            ScheduledPost.scheduled_at >= start_date,
            ScheduledPost.scheduled_at <= end_date
        )
        result = await self.db.execute(query)
        posts = result.scalars().all()
        
        calendar_data = {}
        for post in posts:
            date_str = post.scheduled_at.date().isoformat()
            if date_str not in calendar_data:
                calendar_data[date_str] = []
            calendar_data[date_str].append(post)
            
        return calendar_data
