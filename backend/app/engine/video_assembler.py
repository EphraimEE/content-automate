from __future__ import annotations

import logging
import os
import shutil
import subprocess
import re
from pathlib import Path
from typing import List, Any
from dataclasses import dataclass
import ffmpeg
from app.config import get_settings
from app.engine.media_fetcher import MediaClip, get_ffmpeg_binary

logger = logging.getLogger(__name__)

@dataclass
class OutputConfig:
    width: int = 1080
    height: int = 1920
    fps: int = 30
    codec: str = "libx264"
    bitrate: str = "4500k"
    aspect_ratio: str = "9:16"

def get_audio_duration(audio_path: str | Path, ffmpeg_bin: str) -> float:
    """Probes the exact duration of an audio file in seconds using FFmpeg."""
    try:
        cmd = [ffmpeg_bin, "-i", str(audio_path)]
        res = subprocess.run(cmd, capture_output=True, text=True)
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.?\d*)", res.stderr)
        if match:
            h, m, s = match.groups()
            return float(h) * 3600 + float(m) * 60 + float(s)
    except Exception as e:
        logger.warning(f"Could not probe audio duration: {e}")
    return 60.0

class VideoAssembler:
    """
    FFmpeg-based video assembly.
    Guarantees continuous visual scenes across the entire audio voiceover duration.
    """
    
    def __init__(self):
        self.settings = get_settings()
        
    def assemble(
        self,
        project_id: str,
        segments: List[Any],
        media_clips: List[MediaClip],
        audio_path: str | Path,
        subtitle_path: str | Path,
        output_config: OutputConfig
    ) -> Path:
        """
        Composites final video.
        Pipeline:
        1. Probe audio duration
        2. Filter and pad media clips to ensure 100% visual coverage across audio duration
        3. Scale and crop each clip to target aspect ratio (e.g. 1080x1920)
        4. Concatenate visual streams
        5. Burn in karaoke animated subtitles
        6. Encode H.264/AAC with -shortest so video stops precisely when audio finishes
        """
        output_dir = Path(self.settings.media_path) / project_id
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / "output.mp4"
        
        ffmpeg_bin = get_ffmpeg_binary()
        bin_dir = str(Path(ffmpeg_bin).parent)
        if bin_dir not in os.environ.get("PATH", ""):
            os.environ["PATH"] = f"{bin_dir}:{os.environ.get('PATH', '')}"

        if not shutil.which("ffmpeg") and not os.path.exists(ffmpeg_bin):
            raise RuntimeError("FFmpeg is not installed or not in PATH.")

        # Probe exact audio duration
        audio_dur = get_audio_duration(audio_path, ffmpeg_bin)
        logger.info(f"Assembling video for project {project_id}. Voiceover duration: {audio_dur:.2f}s")

        # Filter for valid clips with verified integrity
        from app.engine.media_fetcher import is_valid_mp4
        valid_clips = []
        for c in media_clips:
            if is_valid_mp4(c.path):
                valid_clips.append(c)
            else:
                logger.warning(f"Clip {c.path.name} failed MP4 validation; skipping.")

        if not valid_clips:
            logger.warning("No valid media clips found; generating animated procedural backdrop.")
            from app.engine.media_fetcher import MediaFetcher
            fallback_clip = MediaFetcher().generate_procedural_clip(
                duration=max(audio_dur + 5.0, 60.0),
                width=output_config.width,
                height=output_config.height,
                index=0
            )
            valid_clips = [fallback_clip]

        # Ensure video duration covers the full audio duration (prevent talking on blank/frozen screen)
        total_video_dur = sum(c.duration for c in valid_clips)
        padded_clips = list(valid_clips)
        if total_video_dur < audio_dur:
            logger.info(
                f"Total clip duration ({total_video_dur:.2f}s) is shorter than audio ({audio_dur:.2f}s). "
                f"Seamlessly cycling visual scenes to match audio..."
            )
            idx = 0
            while total_video_dur < (audio_dur + 5.0) and len(padded_clips) < 200:
                c = valid_clips[idx % len(valid_clips)]
                padded_clips.append(c)
                total_video_dur += c.duration
                idx += 1

        logger.info(
            f"Compositing {len(padded_clips)} video scene(s) (totaling {total_video_dur:.2f}s) "
            f"for {audio_dur:.2f}s audio..."
        )
        
        def build_joined_video():
            streams = []
            for i, clip in enumerate(padded_clips):
                # ffmpeg-python dedupes identical inputs into one node; a unique (harmless)
                # thread_queue_size per instance keeps repeated clips as separate inputs.
                v_input = ffmpeg.input(str(clip.path), thread_queue_size=64 + i)
                v_stream = v_input.video.filter(
                    'scale', output_config.width, output_config.height, force_original_aspect_ratio='increase'
                )
                v_stream = v_stream.filter('crop', output_config.width, output_config.height)
                v_stream = v_stream.filter('setsar', '1')
                streams.append(v_stream)
            if len(streams) > 1:
                return ffmpeg.concat(*streams, v=1, a=0)
            return streams[0]

        joined_video = build_joined_video()
            
        audio_input = ffmpeg.input(str(audio_path)).audio
        
        # Overlay subtitles if available
        sub_path_escaped = str(subtitle_path).replace("\\", "/").replace(":", "\\:")
        try:
            subtitled_video = joined_video.filter('subtitles', sub_path_escaped)
            out = ffmpeg.output(
                subtitled_video,
                audio_input,
                str(output_file),
                vcodec=output_config.codec,
                pix_fmt='yuv420p',
                acodec='aac',
                video_bitrate=output_config.bitrate,
                r=output_config.fps,
                shortest=None
            )
            out.run(cmd=ffmpeg_bin, overwrite_output=True, capture_stdout=True, capture_stderr=True)
            logger.info(f"Successfully assembled video with subtitles at {output_file}")
            return output_file
        except ffmpeg.Error as sub_err:
            err_msg = sub_err.stderr.decode() if sub_err.stderr else str(sub_err)
            logger.warning(f"Subtitled assembly failed ({err_msg[:200]}), assembling without subtitles...")
        except Exception as sub_err:
            logger.warning(f"Subtitled assembly failed ({sub_err}), assembling without subtitles...")

        # Assembled video without subtitle burn-in fallback
        try:
            out = ffmpeg.output(
                build_joined_video(),
                ffmpeg.input(str(audio_path)).audio,
                str(output_file),
                vcodec=output_config.codec,
                pix_fmt='yuv420p',
                acodec='aac',
                video_bitrate=output_config.bitrate,
                r=output_config.fps,
                shortest=None
            )
            out.run(cmd=ffmpeg_bin, overwrite_output=True, capture_stdout=True, capture_stderr=True)
            logger.info(f"Successfully assembled video at {output_file}")
            return output_file
        except ffmpeg.Error as e:
            err_msg = e.stderr.decode() if e.stderr else str(e)
            logger.error(f"FFmpeg assembly failed: {err_msg}")
            raise RuntimeError(f"FFmpeg video assembly failed: {err_msg[:300]}")
