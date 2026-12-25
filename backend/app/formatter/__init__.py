"""Platform-specific content formatters."""

from app.formatter.base import BaseFormatter, FormattedContent, VideoSpec
from app.formatter.youtube_formatter import YouTubeFormatter
from app.formatter.tiktok_formatter import TikTokFormatter
from app.formatter.twitter_formatter import TwitterFormatter

def get_formatter(platform: str) -> BaseFormatter:
    """Factory to retrieve a platform formatter by name."""
    p = platform.lower()
    if p in ("youtube", "youtube_shorts"):
        return YouTubeFormatter(is_shorts=(p == "youtube_shorts"))
    elif p == "tiktok":
        return TikTokFormatter()
    elif p in ("twitter", "x"):
        return TwitterFormatter()
    raise ValueError(f"Unknown platform: {platform}")

__all__ = [
    "BaseFormatter",
    "FormattedContent",
    "VideoSpec",
    "YouTubeFormatter",
    "TikTokFormatter",
    "TwitterFormatter",
    "get_formatter",
]
