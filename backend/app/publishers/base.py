from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from app.models import PlatformAccount
from pydantic import BaseModel
from app.formatter.base import FormattedContent

logger = logging.getLogger(__name__)

class PublishResult(BaseModel):
    """Result of a publish operation."""
    success: bool
    platform_post_id: Optional[str] = None
    url: Optional[str] = None
    error_message: Optional[str] = None


class BasePublisher(ABC):
    """Abstract base class for platform publishers."""

    @abstractmethod
    async def get_auth_url(self, state: str) -> str:
        """
        Get the OAuth authorization URL for the platform.

        Args:
            state: State parameter to prevent CSRF.

        Returns:
            The authorization URL.
        """
        pass

    @abstractmethod
    async def handle_callback(self, code: str, state: str) -> Dict[str, Any]:
        """
        Handle the OAuth callback and exchange code for tokens.

        Args:
            code: The authorization code.
            state: The state parameter from the callback.

        Returns:
            Dictionary containing the tokens and account metadata.
        """
        pass

    @abstractmethod
    async def refresh_token(self, account: PlatformAccount) -> bool:
        """
        Refresh the access token for the account.

        Args:
            account: The platform account model.

        Returns:
            True if successful, False otherwise.
        """
        pass

    @abstractmethod
    async def publish(self, content: FormattedContent, account: PlatformAccount) -> PublishResult:
        """
        Publish content to the platform.

        Args:
            content: The formatted content to publish.
            account: The platform account to publish as.

        Returns:
            The publish result.
        """
        pass

    @abstractmethod
    async def get_post_status(self, post_id: str, account: PlatformAccount) -> Dict[str, Any]:
        """
        Get the status of a published post.

        Args:
            post_id: The ID of the post on the platform.
            account: The platform account.

        Returns:
            Dictionary with status information.
        """
        pass
