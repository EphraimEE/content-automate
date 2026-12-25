from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import ffmpeg
from app.config import get_settings
from google import genai
from pydantic import BaseModel

from .base import BaseFormatter, FormattedContent, VideoSpec

logger = logging.getLogger(__name__)

class YouTubeFormatter(BaseFormatter):
    """YouTube platform formatter for generating metadata and converting video."""

    def __init__(self, is_shorts: bool = False):
        self.is_shorts = is_shorts

    @property
    def platform_spec(self) -> VideoSpec:
        if self.is_shorts:
            return VideoSpec(
                max_duration_seconds=180,  # YouTube Shorts supports up to 3 minutes (180s)
                max_size_bytes=10 * 1024 * 1024 * 1024,  # 10GB limit typically, but keep it sane
                resolution="1080x1920",
                codec="libx264",
                audio_codec="aac",
                max_framerate=60,
                aspect_ratio="9:16"
            )
        else:
            return VideoSpec(
                max_duration_seconds=12 * 60 * 60,  # 12 hours
                max_size_bytes=128 * 1024 * 1024 * 1024,  # 128GB limit
                resolution="1920x1080",
                codec="libx264",
                audio_codec="aac",
                max_framerate=60,
                aspect_ratio="16:9"
            )

    async def format_video(self, input_path: Path, output_path: Path, config: Dict[str, Any] = None) -> Path:
        """Format video for YouTube using ffmpeg."""
        logger.info(f"Formatting video for YouTube: {input_path} -> {output_path}")
        spec = self.platform_spec
        
        try:
            stream = ffmpeg.input(str(input_path))
            
            # Use specific scale based on aspect ratio
            if self.is_shorts:
                stream = ffmpeg.filter(stream, 'scale', 1080, 1920, force_original_aspect_ratio='decrease')
                stream = ffmpeg.filter(stream, 'pad', 1080, 1920, '(ow-iw)/2', '(oh-ih)/2')
            else:
                stream = ffmpeg.filter(stream, 'scale', 1920, 1080, force_original_aspect_ratio='decrease')
                stream = ffmpeg.filter(stream, 'pad', 1920, 1080, '(ow-iw)/2', '(oh-ih)/2')

            stream = ffmpeg.output(
                stream, 
                str(output_path),
                vcodec=spec.codec,
                acodec=spec.audio_codec,
                r=spec.max_framerate,
                pix_fmt='yuv420p',
                f='mp4'
            )
            
            # Overwrite output
            ffmpeg.run(stream, overwrite_output=True, capture_stdout=True, capture_stderr=True)
            logger.info("Video formatting complete.")
            return output_path
            
        except ffmpeg.Error as e:
            logger.error(f"FFmpeg error: {e.stderr.decode() if e.stderr else str(e)}")
            raise RuntimeError(f"Failed to format video for YouTube: {e}")

    async def generate_metadata(self, script: str, style: str) -> FormattedContent:
        """Generate YouTube metadata using Gemini."""
        settings = get_settings()
        client = genai.Client(api_key=settings.gemini_api_key)
        
        shorts_context = "This is for a YouTube Short (under 60s)." if self.is_shorts else "This is for a standard YouTube video."
        prompt = f"""
        Generate metadata for a YouTube video based on the following script and style.
        {shorts_context}
        Script: {script}
        Style: {style}
        
        Provide the output in JSON format with the following keys:
        - title (string, max 100 chars, SEO optimized)
        - description (string, max 5000 chars, engaging)
        - tags (list of strings, max 500 chars total when comma separated)
        - hashtags (list of strings, include in description if not there)
        """
        
        try:
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
                config=genai.types.GenerateContentConfig(
                    response_mime_type="application/json",
                ),
            )
            data = json.loads(response.text)
            
            title = data.get("title", "")[:100]
            description = data.get("description", "")[:5000]
            tags = data.get("tags", [])
            hashtags = data.get("hashtags", [])
            
            if self.is_shorts and "#shorts" not in [h.lower() for h in hashtags]:
                hashtags.append("#shorts")
                description += "\n#shorts"

            return FormattedContent(
                video_path=Path(""), # Placeholder, populated by caller
                title=title,
                description=description,
                tags=tags,
                hashtags=hashtags,
                extra_metadata={
                    "categoryId": "22", # People & Blogs default
                    "privacyStatus": "private" 
                }
            )
        except Exception as e:
            logger.error(f"Failed to generate metadata for YouTube: {e}")
            raise

    async def validate_output(self, video_path: Path) -> bool:
        """Validate YouTube constraints."""
        try:
            probe = ffmpeg.probe(str(video_path))
            video_stream = next((stream for stream in probe['streams'] if stream['codec_type'] == 'video'), None)
            audio_stream = next((stream for stream in probe['streams'] if stream['codec_type'] == 'audio'), None)
            
            if not video_stream or not audio_stream:
                logger.error("Missing video or audio stream")
                return False
                
            if video_stream['codec_name'] != 'h264':
                logger.error(f"Invalid video codec: {video_stream['codec_name']}, expected h264")
                return False
                
            if audio_stream['codec_name'] != 'aac':
                logger.error(f"Invalid audio codec: {audio_stream['codec_name']}, expected aac")
                return False
                
            duration = float(probe['format']['duration'])
            if self.is_shorts and duration > self.platform_spec.max_duration_seconds:
                logger.error(f"Shorts duration {duration} exceeds max {self.platform_spec.max_duration_seconds}")
                return False
                
            return True
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            return False
