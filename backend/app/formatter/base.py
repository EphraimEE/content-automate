from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

logger = logging.getLogger(__name__)

@dataclass
class VideoSpec:
    """Platform-specific video constraints."""
    max_duration_seconds: int
    max_size_bytes: int
    resolution: str  # e.g., "1920x1080" or "1080x1920"
    codec: str  # e.g., "libx264"
    audio_codec: str  # e.g., "aac"
    max_framerate: int
    aspect_ratio: str  # e.g., "16:9" or "9:16"


class FormattedContent(BaseModel):
    """Result of formatting content for a platform."""
    video_path: Path
    title: str
    description: str
    tags: List[str]
    hashtags: List[str]
    extra_metadata: Dict[str, Any] = {}


class BaseFormatter(ABC):
    """Abstract base class for all platform formatters."""

    @property
    @abstractmethod
    def platform_spec(self) -> VideoSpec:
        """The video specifications for this platform."""
        pass

    @abstractmethod
    async def format_video(self, input_path: Path, output_path: Path, config: Dict[str, Any] = None) -> Path:
        """
        Format a video to meet platform specifications.

        Args:
            input_path: Path to the input video.
            output_path: Desired output path.
            config: Additional platform-specific configuration.

        Returns:
            Path to the formatted video.
        """
        pass

    @abstractmethod
    async def generate_metadata(self, script: str, style: str) -> FormattedContent:
        """
        Generate platform-specific metadata (title, description, tags).

        Args:
            script: The script of the content.
            style: The style of the content.

        Returns:
            FormattedContent object without the video_path.
        """
        pass

    @abstractmethod
    async def validate_output(self, video_path: Path) -> bool:
        """
        Validate that the video meets the platform specifications.

        Args:
            video_path: Path to the video to validate.

        Returns:
            True if the video meets the specifications, False otherwise.
        """
        pass
