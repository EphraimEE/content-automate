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

class TwitterFormatter(BaseFormatter):
    """Twitter (X) platform formatter for generating metadata and converting video."""

    @property
    def platform_spec(self) -> VideoSpec:
        return VideoSpec(
            max_duration_seconds=140,  # 2:20 min for standard users
            max_size_bytes=512 * 1024 * 1024,  # 512 MB
            resolution="1280x720",  # Twitter recommends 1280x720 or 720x1280
            codec="libx264",
            audio_codec="aac",
            max_framerate=60,
            aspect_ratio="16:9"  # Or 1:1, 9:16
        )

    async def format_video(self, input_path: Path, output_path: Path, config: Dict[str, Any] = None) -> Path:
        """Format video for Twitter using ffmpeg."""
        logger.info(f"Formatting video for Twitter: {input_path} -> {output_path}")
        spec = self.platform_spec
        
        try:
            stream = ffmpeg.input(str(input_path))
            
            # Twitter works well with 1280x720
            stream = ffmpeg.filter(stream, 'scale', 1280, 720, force_original_aspect_ratio='decrease')
            stream = ffmpeg.filter(stream, 'pad', 1280, 720, '(ow-iw)/2', '(oh-ih)/2')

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
            raise RuntimeError(f"Failed to format video for Twitter: {e}")

    async def generate_metadata(self, script: str, style: str) -> FormattedContent:
        """Generate Twitter metadata using Gemini."""
        settings = get_settings()
        client = genai.Client(api_key=settings.gemini_api_key)
        
        prompt = f"""
        Generate a tweet for a video based on the following script and style.
        Script: {script}
        Style: {style}
        
        Provide the output in JSON format with the following keys:
        - tweet_text (string, max 280 chars, engaging, includes hashtags)
        - thread_text (list of strings, optional additional tweets if a thread is better)
        - hashtags (list of strings, max 3)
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
            
            description = data.get("tweet_text", "")
            if len(description) > 280:
                description = description[:277] + "..."
                
            thread_text = data.get("thread_text", [])
            hashtags = data.get("hashtags", [])[:3]

            return FormattedContent(
                video_path=Path(""),
                title="Twitter Post", # Twitter doesn't use titles like YT
                description=description,
                tags=[], 
                hashtags=hashtags,
                extra_metadata={
                    "thread_text": thread_text
                }
            )
        except Exception as e:
            logger.error(f"Failed to generate metadata for Twitter: {e}")
            raise

    async def validate_output(self, video_path: Path) -> bool:
        """Validate Twitter constraints."""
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
                logger.error(f"Twitter duration {duration} exceeds max {self.platform_spec.max_duration_seconds}")
                return False
                
            return True
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            return False
