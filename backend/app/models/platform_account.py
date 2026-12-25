"""PlatformAccount model — stores OAuth tokens for connected platforms."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Enum, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.schedule import Platform
from app.security import EncryptedText

_TAG_ONLY_PREFIXES = ("connected_token_", "mock_", "tag_only_", "new_mock_")


class PlatformAccount(Base):
    """An OAuth-connected platform account (YouTube, TikTok, or X)."""

    __tablename__ = "platform_accounts"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    platform: Mapped[Platform] = mapped_column(
        Enum(Platform),
        nullable=False,
    )
    account_name: Mapped[str] = mapped_column(String(255), nullable=False)
    account_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # OAuth tokens — encrypted at rest via Fernet (keyed from APP_SECRET_KEY)
    access_token: Mapped[str] = mapped_column(EncryptedText, nullable=False)
    refresh_token: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    token_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    connected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        server_default=func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<PlatformAccount {self.platform.value}:{self.account_name} "
            f"active={self.is_active} oauth={self.oauth_connected}>"
        )

    @property
    def oauth_connected(self) -> bool:
        """True only when a real OAuth access token is present (not a tag-only placeholder)."""
        token = (self.access_token or "").strip()
        return bool(token) and not token.startswith(_TAG_ONLY_PREFIXES)

    @property
    def auth_mode(self) -> str:
        """Returns 'oauth' for real OAuth authorization or 'tag_only' for handle-only tags."""
        return "oauth" if self.oauth_connected else "tag_only"

    @property
    def is_token_expired(self) -> bool:
        """Check if the OAuth token has expired."""
        if self.token_expires_at is None:
            return False
        exp = self.token_expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= exp
