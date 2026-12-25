"""Project model — represents a single content generation job."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, String, Text, func
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class ProjectStatus(str, enum.Enum):
    """Lifecycle states of a content project."""

    DRAFT = "draft"
    SCRIPTING = "scripting"
    GENERATING_AUDIO = "generating_audio"
    FETCHING_MEDIA = "fetching_media"
    ASSEMBLING = "assembling"
    FORMATTING = "formatting"
    READY = "ready"
    PUBLISHED = "published"
    FAILED = "failed"


class ContentStyle(str, enum.Enum):
    """Script / video style presets."""

    EDUCATIONAL = "educational"
    STORYTELLING = "storytelling"
    LISTICLE = "listicle"
    NEWS = "news"
    MOTIVATIONAL = "motivational"


class Project(Base):
    """A content generation project from prompt to published video."""

    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    script: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_path: Mapped[str | None] = mapped_column(String(500), nullable=True)

    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus),
        default=ProjectStatus.DRAFT,
        nullable=False,
    )
    style: Mapped[ContentStyle] = mapped_column(
        Enum(ContentStyle),
        default=ContentStyle.EDUCATIONAL,
        nullable=False,
    )

    # JSON fields — target platforms & per-platform metadata
    target_platforms: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    metadata_: Mapped[dict | None] = mapped_column("metadata", JSON, nullable=True)

    # Error tracking
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Celery task tracking
    task_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    # Relationships
    scheduled_posts: Mapped[list["ScheduledPost"]] = relationship(  # noqa: F821
        back_populates="project",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Project {self.id[:8]}… status={self.status.value}>"
