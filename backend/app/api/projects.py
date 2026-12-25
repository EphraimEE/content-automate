from __future__ import annotations

import logging
import shutil
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, computed_field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Project, ProjectStatus, ContentStyle, Platform
from app.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/projects", tags=["projects"])

class ProjectCreate(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=2000)
    style: ContentStyle
    target_platforms: List[Platform] = Field(..., min_length=1, max_length=10)
    target_duration: Optional[int] = Field(default=60, ge=15, le=300)

class ProjectUpdate(BaseModel):
    prompt: Optional[str] = Field(default=None, min_length=1, max_length=2000)
    script: Optional[str] = Field(default=None, max_length=25000)
    style: Optional[ContentStyle] = None
    target_platforms: Optional[List[Platform]] = Field(default=None, max_length=10)
    target_duration: Optional[int] = Field(default=None, ge=15, le=300)

class ProjectResponse(BaseModel):
    id: str
    prompt: str
    script: Optional[str] = None
    audio_path: Optional[str] = None
    video_path: Optional[str] = None
    style: ContentStyle
    status: ProjectStatus
    target_platforms: Optional[List[Any]] = None
    metadata_: Optional[Dict[str, Any]] = Field(default=None, alias="metadata_")
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    @computed_field
    def metadata(self) -> Optional[Dict[str, Any]]:
        return self.metadata_

class ProjectListResponse(BaseModel):
    total: int
    items: List[ProjectResponse]

@router.post("/", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(project_in: ProjectCreate, db: AsyncSession = Depends(get_db)):
    """Create a new project from a prompt."""
    try:
        meta = {"target_duration": project_in.target_duration or 60}
        new_project = Project(
            prompt=project_in.prompt,
            style=project_in.style,
            target_platforms=project_in.target_platforms,
            status=ProjectStatus.DRAFT,
            metadata_=meta
        )
        db.add(new_project)
        await db.commit()
        await db.refresh(new_project)
        logger.info(f"Created new project with ID: {new_project.id} (duration ~{project_in.target_duration}s)")
        return new_project
    except Exception as e:
        logger.error(f"Error creating project: {e}")
        await db.rollback()
        raise HTTPException(status_code=500, detail="Failed to create project")

@router.get("/", response_model=ProjectListResponse)
async def list_projects(
    status_filter: Optional[ProjectStatus] = None,
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """List all projects with optional status filter and pagination."""
    query = select(Project)
    if status_filter:
        query = query.where(Project.status == status_filter)
    
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)
    
    query = query.limit(limit).offset(offset).order_by(Project.id.desc())
    result = await db.execute(query)
    projects = result.scalars().all()
    
    return ProjectListResponse(total=total or 0, items=projects)

@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str, db: AsyncSession = Depends(get_db)):
    """Get single project with all details."""
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project

@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(project_id: str, update_data: ProjectUpdate, db: AsyncSession = Depends(get_db)):
    """Update project details."""
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    update_dict = update_data.model_dump(exclude_unset=True)
    for key, value in update_dict.items():
        setattr(project, key, value)
        
    await db.commit()
    await db.refresh(project)
    logger.info(f"Updated project {project_id}")
    return project

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(project_id: str, db: AsyncSession = Depends(get_db)):
    """Delete project and all associated media files."""
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    await db.delete(project)
    await db.commit()
    
    settings = get_settings()
    base_media = Path(settings.media_path).resolve()
    media_dir = (base_media / Path(str(project_id)).name).resolve()
    if media_dir.parent == base_media and media_dir.exists() and media_dir.is_dir():
        try:
            shutil.rmtree(media_dir)
            logger.info(f"Deleted media directory for project {project_id}")
        except Exception as e:
            logger.error(f"Failed to delete media directory for project {project_id}: {e}")
            
    logger.info(f"Deleted project {project_id}")
