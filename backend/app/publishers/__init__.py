"""Platform API publishers for OAuth-based content posting."""

from app.publishers.base import BasePublisher, PublishResult
from app.publishers.youtube_publisher import YouTubePublisher
from app.publishers.tiktok_publisher import TikTokPublisher
from app.publishers.twitter_publisher import TwitterPublisher

def get_publisher(platform: str) -> BasePublisher:
    """Factory to retrieve a platform publisher by name."""
    p = platform.lower()
    if p in ("youtube", "youtube_shorts"):
        return YouTubePublisher()
    elif p == "tiktok":
        return TikTokPublisher()
    elif p in ("twitter", "x"):
        return TwitterPublisher()
    raise ValueError(f"Unknown platform: {platform}")

__all__ = [
    "BasePublisher",
    "PublishResult",
    "YouTubePublisher",
    "TikTokPublisher",
    "TwitterPublisher",
    "get_publisher",
]
