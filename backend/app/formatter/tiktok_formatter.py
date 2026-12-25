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

class TikTokFormatter(BaseFormatter):
    """TikTok platform formatter for generating metadata and converting video."""

    @property
    def platform_spec(self) -> VideoSpec:
        return VideoSpec(
            max_duration_seconds=600,  # 10 minutes max for TikTok
            max_size_bytes=4 * 1024 * 1024 * 1024,  # 4GB max
            resolution="1080x1920",
            codec="libx264",
            audio_codec="aac",
            max_framerate=60,
            aspect_ratio="9:16"
        )

    async def format_video(self, input_path: Path, output_path: Path, config: Dict[str, Any] = None) -> Path:
        """Format video for TikTok using ffmpeg."""
        logger.info(f"Formatting video for TikTok: {input_path} -> {output_path}")
        spec = self.platform_spec
        
        try:
            stream = ffmpeg.input(str(input_path))
            
            # TikTok strict 9:16 vertical
            stream = ffmpeg.filter(stream, 'scale', 1080, 1920, force_original_aspect_ratio='decrease')
            stream = ffmpeg.filter(stream, 'pad', 1080, 1920, '(ow-iw)/2', '(oh-ih)/2')

            stream = ffmpeg.output(
                stream, 
                str(output_path),
                vcodec=spec.codec,
                acodec=spec.audio_codec,
                r=spec.max_framerate,
                pix_fmt='yuv420p',
                f='mp4'
            )
            
            ffmpeg.run(stream, overwrite_output=True, capture_stdout=True, capture_stderr=True)
            logger.info("Video formatting complete.")
            return output_path
            
        except ffmpeg.Error as e:
            logger.error(f"FFmpeg error: {e.stderr.decode() if e.stderr else str(e)}")
            raise RuntimeError(f"Failed to format video for TikTok: {e}")

    async def generate_metadata(self, script: str, style: str) -> FormattedContent:
        """Generate TikTok metadata using Gemini."""
        settings = get_settings()
        client = genai.Client(api_key=settings.gemini_api_key)
        
        prompt = f"""
        Generate metadata for a TikTok video based on the following script and style.
        Script: {script}
        Style: {style}
        
        Provide the output in JSON format with the following keys:
        - title (string, short punchy title)
        - description (string, max 2200 chars including hashtags, trend-focused)
        - hashtags (list of strings, include high-traffic and niche tags)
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
            
            title = data.get("title", "")
            description = data.get("description", "")[:2200]
            hashtags = data.get("hashtags", [])
            
            return FormattedContent(
                video_path=Path(""),
                title=title,
                description=description,
                tags=[], # TikTok mainly uses hashtags
                hashtags=hashtags,
                extra_metadata={
                    "privacy_level": "PRIVATE_TO_ME", 
                    "disable_comment": False,
                    "disable_duet": False,
                    "disable_stitch": False
                }
            )
        except Exception as e:
            logger.error(f"Failed to generate metadata for TikTok: {e}")
            raise

    async def validate_output(self, video_path: Path) -> bool:
        """Validate TikTok constraints."""
        try:
            probe = ffmpeg.probe(str(video_path))
            video_stream = next((stream for stream in probe['streams'] if stream['codec_type'] == 'video'), None)
            audio_stream = next((stream for stream in probe['streams'] if stream['codec_type'] == 'audio'), None)
            
            if not video_stream or not audio_stream:
                return False
                
            if video_stream['codec_name'] != 'h264' or audio_stream['codec_name'] != 'aac':
                return False
                
            duration = float(probe['format']['duration'])
            if duration > self.platform_spec.max_duration_seconds:
                return False
                
            width = int(video_stream['width'])
            height = int(video_stream['height'])
            if width != 1080 or height != 1920:
                logger.warning(f"TikTok resolution {width}x{height} is not exact 1080x1920")
                
            return True
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            return False
