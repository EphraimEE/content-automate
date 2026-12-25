"""ScheduledPost model — tracks when and where content is published."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Platform(str, enum.Enum):
    """Supported publishing platforms."""

    YOUTUBE = "youtube"
    TIKTOK = "tiktok"
    TWITTER = "twitter"


class PostStatus(str, enum.Enum):
    """Lifecycle states of a scheduled post."""

    QUEUED = "queued"
    PUBLISHING = "publishing"
    PUBLISHED = "published"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ScheduledPost(Base):
    """A scheduled or completed publication to a specific platform."""

    __tablename__ = "scheduled_posts"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    platform: Mapped[Platform] = mapped_column(
        Enum(Platform),
        nullable=False,
    )
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    status: Mapped[PostStatus] = mapped_column(
        Enum(PostStatus),
        default=PostStatus.QUEUED,
        nullable=False,
    )

    # Platform-specific post ID returned after publishing
    platform_post_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    platform_account_id: Mapped[str | None] = mapped_column(String(36), nullable=True)

    # Error tracking
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    # Relationships
    project: Mapped["Project"] = relationship(  # noqa: F821
        back_populates="scheduled_posts",
    )

    def __repr__(self) -> str:
        return (
            f"<ScheduledPost {self.id[:8]}… "
            f"platform={self.platform.value} status={self.status.value}>"
        )
