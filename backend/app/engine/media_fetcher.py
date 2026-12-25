from __future__ import annotations

import logging
import asyncio
import os
import shutil
import subprocess
import hashlib
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
import httpx
from app.config import get_settings

logger = logging.getLogger(__name__)

def get_ffmpeg_binary() -> str:
    """Returns absolute path to ffmpeg binary from imageio-ffmpeg or venv."""
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass

    venv_bin = Path(__file__).resolve().parent.parent.parent / ".venv" / "bin" / "ffmpeg"
    if venv_bin.exists():
        return str(venv_bin)

    which = shutil.which("ffmpeg")
    if which:
        return which

    return "ffmpeg"

# Ensure ffmpeg binary directory is on PATH for subprocesses and libraries
try:
    _ffmpeg_path = get_ffmpeg_binary()
    _ffmpeg_dir = str(Path(_ffmpeg_path).parent)
    if _ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{_ffmpeg_dir}:{os.environ.get('PATH', '')}"
except Exception:
    pass

def is_valid_mp4(path: Path) -> bool:
    """Checks if an MP4 file exists, is non-empty, and can be read by FFmpeg without error."""
    if not path.exists() or path.stat().st_size < 10000:
        return False
    try:
        ffmpeg_bin = get_ffmpeg_binary()
        res = subprocess.run(
            [ffmpeg_bin, "-v", "error", "-i", str(path), "-f", "null", "-"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5.0
        )
        return res.returncode == 0
    except Exception:
        return False

class MediaClip(BaseModel):
    path: Path
    duration: float
    width: int
    height: int

class MediaFetcher:
    """
    Stock media retrieval and AI scene image/motion video generator.
    Provides multi-tier visual scene generation:
    1. Pixabay HD stock videos (matching segment keywords)
    2. Pixabay HD stock photos converted to Ken Burns motion video (matching keywords)
    3. Topic-level Pixabay stock photo converted to Ken Burns motion video
    4. AI scene generation (Pollinations Flux/Turbo) converted to motion video
    5. Animated procedural dynamic canvas fallback (no blank/black screens)
    """
    
    def __init__(self):
        self.settings = get_settings()
        self.pexels_api_key = self.settings.pexels_api_key
        self.pixabay_api_key = self.settings.pixabay_api_key
        self.cache_dir = Path(self.settings.media_path) / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    async def download_file(self, url: str, output_path: str | Path) -> Path:
        """Downloads and caches any media file with atomic streaming."""
        output_path = Path(output_path)
        if output_path.exists() and output_path.stat().st_size > 2000:
            return output_path

        tmp_path = output_path.with_suffix(f".tmp_{os.getpid()}.download")
        try:
            async with httpx.AsyncClient(follow_redirects=True, timeout=35.0) as client:
                async with client.stream("GET", url) as response:
                    response.raise_for_status()
                    with open(tmp_path, "wb") as f:
                        async for chunk in response.aiter_bytes():
                            f.write(chunk)
            if tmp_path.exists() and tmp_path.stat().st_size > 1000:
                tmp_path.replace(output_path)
                return output_path
        except Exception as e:
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except Exception:
                    pass
            raise e
        return output_path

    async def download_video(self, video_url: str, output_path: str | Path) -> Path:
        return await self.download_file(video_url, output_path)

    async def download_image(self, image_url: str, output_path: str | Path) -> Path:
        return await self.download_file(image_url, output_path)

    async def search_pixabay_videos(self, query: str, count: int = 5) -> List[Dict[str, Any]]:
        """Searches Pixabay for relevant stock videos."""
        if not self.pixabay_api_key:
            return []
        
        clean_q = re.sub(r"[^a-zA-Z0-9\s]", " ", query)
        clean_q = " ".join(clean_q.split()).strip()
        if not clean_q:
            return []

        url = "https://pixabay.com/api/videos/"
        params = {
            "key": self.pixabay_api_key,
            "q": clean_q[:80],
            "per_page": count,
            "safesearch": "true",
        }
        
        async with httpx.AsyncClient(timeout=12.0) as client:
            try:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    hits = response.json().get("hits", [])
                    if hits:
                        return hits
                
                # Fallback to individual keywords
                words = [w for w in clean_q.split() if len(w) >= 4]
                for word in words:
                    p = {"key": self.pixabay_api_key, "q": word, "per_page": count, "safesearch": "true"}
                    r = await client.get(url, params=p)
                    if r.status_code == 200:
                        sub_hits = r.json().get("hits", [])
                        if sub_hits:
                            return sub_hits
                return []
            except Exception as e:
                logger.warning(f"Error searching Pixabay videos for '{clean_q}': {e}")
                return []

    # Alias for compatibility
    async def search_pixabay(self, query: str, count: int = 5) -> List[Dict[str, Any]]:
        return await self.search_pixabay_videos(query, count)

    async def search_pixabay_photos(self, query: str, count: int = 5) -> List[Dict[str, Any]]:
        """Searches Pixabay for relevant high-res stock photos."""
        if not self.pixabay_api_key:
            return []
        
        clean_q = re.sub(r"[^a-zA-Z0-9\s]", " ", query)
        clean_q = " ".join(clean_q.split()).strip()
        if not clean_q:
            return []

        url = "https://pixabay.com/api/"
        params = {
            "key": self.pixabay_api_key,
            "q": clean_q[:80],
            "image_type": "photo",
            "per_page": count,
            "safesearch": "true",
        }
        
        async with httpx.AsyncClient(timeout=12.0) as client:
            try:
                response = await client.get(url, params=params)
                if response.status_code == 200:
                    hits = response.json().get("hits", [])
                    if hits:
                        return hits
                
                # Fallback to individual keywords
                words = [w for w in clean_q.split() if len(w) >= 4]
                for word in words:
                    p = {"key": self.pixabay_api_key, "q": word, "image_type": "photo", "per_page": count, "safesearch": "true"}
                    r = await client.get(url, params=p)
                    if r.status_code == 200:
                        sub_hits = r.json().get("hits", [])
                        if sub_hits:
                            return sub_hits
                return []
            except Exception as e:
                logger.warning(f"Error searching Pixabay photos for query '{clean_q}': {e}")
                return []

    async def create_motion_clip_from_image(
        self,
        image_path: Path,
        duration: float = 5.0,
        width: int = 1080,
        height: int = 1920,
        direction_idx: int = 0
    ) -> MediaClip:
        """
        Converts an image into a dynamic, cinematic Ken Burns zoom/pan video clip
        with smooth alternating camera motion across segments.
        """
        clip_hash = hashlib.md5(f"{image_path.stem}_{int(duration * 10)}_{width}_{height}_{direction_idx}".encode()).hexdigest()
        output_path = self.cache_dir / f"motion_{clip_hash}.mp4"

        if is_valid_mp4(output_path):
            return MediaClip(path=output_path, duration=duration, width=width, height=height)

        ffmpeg_bin = get_ffmpeg_binary()
        fps = 30
        total_frames = max(int(duration * fps), 30)

        # Dynamic camera motions (Zoom In, Pan Left, Zoom Out, Pan Right)
        effects = [
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},zoompan=z='min(zoom+0.0012,1.22)':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},zoompan=z='1.12':d={total_frames}:x='if(lte(on,1),(iw-iw/zoom)/2,x-0.4)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},zoompan=z='if(lte(zoom,1.0),1.22,max(1.0,zoom-0.0012))':d={total_frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},zoompan=z='1.12':d={total_frames}:x='if(lte(on,1),0,min(x+0.4,iw-iw/zoom))':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps}",
        ]
        vf = effects[direction_idx % len(effects)]
        tmp_output = output_path.with_suffix(f".tmp_{os.getpid()}.mp4")

        cmd = [
            ffmpeg_bin, "-y",
            "-loop", "1",
            "-i", str(image_path),
            "-vf", vf,
            "-t", str(max(duration, 1.0)),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            str(tmp_output)
        ]

        logger.info(f"Rendering Ken Burns motion clip ({image_path.name}, {duration:.1f}s, motion {direction_idx % len(effects)})...")
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await proc.communicate()

        if proc.returncode == 0 and is_valid_mp4(tmp_output):
            tmp_output.replace(output_path)
            return MediaClip(path=output_path, duration=duration, width=width, height=height)

        if tmp_output.exists():
            try:
                tmp_output.unlink()
            except Exception:
                pass

        logger.warning(f"FFmpeg motion clip error: {stderr.decode()[:200]}")
        return self.generate_procedural_clip(duration=duration, width=width, height=height, index=direction_idx)

    async def create_clip_from_video(
        self,
        video_path: Path,
        duration: float = 5.0,
        width: int = 1080,
        height: int = 1920,
    ) -> MediaClip:
        """Trims and scales an existing video file to the exact duration and aspect ratio with atomic write."""
        clip_hash = hashlib.md5(f"{video_path.stem}_{int(duration * 10)}_{width}_{height}".encode()).hexdigest()
        output_path = self.cache_dir / f"vidclip_{clip_hash}.mp4"

        if is_valid_mp4(output_path):
            return MediaClip(path=output_path, duration=duration, width=width, height=height)

        ffmpeg_bin = get_ffmpeg_binary()
        vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1"
        tmp_output = output_path.with_suffix(f".tmp_{os.getpid()}.mp4")
        cmd = [
            ffmpeg_bin, "-y",
            "-i", str(video_path),
            "-vf", vf,
            "-t", str(max(duration, 1.0)),
            "-c:v", "libx264",
            "-r", "30",
            "-pix_fmt", "yuv420p",
            "-an",
            str(tmp_output)
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        await proc.communicate()

        if proc.returncode == 0 and is_valid_mp4(tmp_output):
            tmp_output.replace(output_path)
            return MediaClip(path=output_path, duration=duration, width=width, height=height)

        if tmp_output.exists():
            try:
                tmp_output.unlink()
            except Exception:
                pass

        return MediaClip(path=video_path, duration=duration, width=width, height=height)

    async def generate_ai_scene_image(
        self,
        prompt: str,
        width: int = 1080,
        height: int = 1920
    ) -> Optional[Path]:
        """
        Attempts to generate an AI scene image using Flux / Turbo via Pollinations.
        Returns Path if successful (>10KB), or None if paywalled/timed out.
        DOES NOT generate flat black boxes on failure.
        """
        import urllib.parse
        clean_prompt = " ".join(prompt.split())[:200]
        enhanced = f"cinematic 8k, photorealistic masterpiece, atmospheric lighting, high detail, {clean_prompt}"
        encoded_prompt = urllib.parse.quote(enhanced)

        prompt_hash = hashlib.md5(f"{clean_prompt}_{width}_{height}".encode()).hexdigest()
        image_path = self.cache_dir / f"ai_{prompt_hash}.jpg"

        if image_path.exists() and image_path.stat().st_size > 15000:
            return image_path

        urls_to_try = [
            f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&model=flux&nologo=true",
            f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&model=turbo&nologo=true",
        ]

        for url in urls_to_try:
            try:
                async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                    resp = await client.get(url)
                    if resp.status_code == 200 and len(resp.content) > 15000:
                        image_path.write_bytes(resp.content)
                        logger.info(f"AI image generated ({len(resp.content)} bytes) -> {image_path.name}")
                        return image_path
            except Exception as e:
                logger.debug(f"Pollinations model attempt failed: {e}")

        return None

    def generate_procedural_clip(
        self,
        duration: float = 5.0,
        width: int = 1080,
        height: int = 1920,
        index: int = 0
    ) -> MediaClip:
        """
        Generates an aesthetic animated motion canvas using FFmpeg lavfi filters.
        Guarantees that video is NEVER a static black screen.
        """
        clip_name = f"canvas_w{width}_h{height}_d{int(duration * 10)}_idx{index}.mp4"
        output_path = self.cache_dir / clip_name
        
        if output_path.exists() and output_path.stat().st_size > 50000:
            return MediaClip(path=output_path, duration=duration, width=width, height=height)

        ffmpeg_bin = get_ffmpeg_binary()
        
        # Color palettes with cinematic blue/violet/amber undertones
        color_themes = [
            ("0x1e1b4b", "0x312e81"),
            ("0x172554", "0x1d4ed8"),
            ("0x450a0a", "0x831843"),
            ("0x022c22", "0x065f46"),
            ("0x18181b", "0x27272a")
        ]
        c0, c1 = color_themes[index % len(color_themes)]

        # Dynamic animated color wave with gentle pulsing
        vf = f"nullsrc=s={width}x{height}:r=30,geq=r='18+14*sin((X+T*30)/90)':g='24+18*cos((Y+T*25)/80)':b='48+35*sin((X+Y+T*35)/110)'"
        cmd = [
            ffmpeg_bin, "-y",
            "-f", "lavfi",
            "-i", vf,
            "-t", str(max(duration, 1.0)),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            str(output_path)
        ]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception as e:
            logger.warning(f"Could not generate procedural motion canvas: {e}")

        return MediaClip(path=output_path, duration=duration, width=width, height=height)

    async def fetch_media_for_segments(
        self,
        segments: List[Any],
        orientation: str = "portrait",
        topic: str = ""
    ) -> List[MediaClip]:
        """
        Multi-tier media fetching and motion clip synthesis:
        1. Pixabay HD stock video matching keywords
        2. Pixabay HD stock photo converted to Ken Burns motion clip
        3. Broad topic Pixabay stock photo converted to Ken Burns motion clip
        4. AI scene image (Pollinations) converted to motion clip
        5. Animated procedural dynamic canvas
        Every segment receives its own high-quality, animated visual clip.
        """
        width = 1080 if orientation == "portrait" else 1920
        height = 1920 if orientation == "portrait" else 1080
        clips = []

        logger.info(f"Beginning media synthesis for {len(segments)} segments. Topic: '{topic}'")

        # Cache of topic-level backup photos to ensure variety
        topic_photo_hits = []
        if self.pixabay_api_key and topic:
            try:
                topic_photo_hits = await self.search_pixabay_photos(topic, count=max(len(segments) + 3, 10))
            except Exception as e:
                logger.warning(f"Failed pre-fetching topic photos: {e}")

        for idx, segment in enumerate(segments):
            raw_keywords = segment.keywords if hasattr(segment, "keywords") and segment.keywords else []
            duration = getattr(segment, "duration_seconds", 5.0) or 5.0
            clip = None

            # Build prioritized search terms for this segment
            search_terms = []
            if raw_keywords:
                clean_kws = [re.sub(r"[^a-zA-Z0-9\s]", "", kw).strip() for kw in raw_keywords if kw]
                search_terms.extend([kw for kw in clean_kws if len(kw) >= 3])

            if hasattr(segment, "text") and segment.text:
                clean_words = [w for w in re.findall(r"[a-zA-Z]{4,}", segment.text) if w.lower() not in {"this", "that", "with", "have", "from", "they", "will", "what", "when", "where", "into", "their", "about", "which", "could", "would", "then", "been", "there"}]
                if clean_words:
                    search_terms.append(" ".join(clean_words[:2]))
                    search_terms.append(clean_words[0])

            if topic:
                search_terms.append(topic)

            # Deduplicate preserving order
            unique_terms = []
            for t in search_terms:
                if t and t not in unique_terms:
                    unique_terms.append(t)

            # -------------------------------------------------------------
            # Tier 1: AI Scene Generation (preferred)
            # -------------------------------------------------------------
            seg_text = (getattr(segment, "text", "") or "").strip()
            ai_prompt = ", ".join(unique_terms[:3]) if unique_terms else (topic or "cinematic digital art")
            if seg_text:
                ai_prompt = f"{ai_prompt}. Scene: {seg_text[:160]}"
            try:
                ai_image = await self.generate_ai_scene_image(ai_prompt, width=width, height=height)
                if ai_image and ai_image.exists() and ai_image.stat().st_size > 15000:
                    clip = await self.create_motion_clip_from_image(
                        ai_image,
                        duration=duration,
                        width=width,
                        height=height,
                        direction_idx=idx
                    )
                    logger.info(f"Segment {idx + 1}/{len(segments)}: Generated AI motion scene")
            except Exception as e:
                logger.warning(f"AI image attempt failed, will try stock media: {e}")

            # -------------------------------------------------------------
            # Tier 2: Search Pixabay Stock Videos (only if AI generation failed)
            # -------------------------------------------------------------
            if not clip and self.pixabay_api_key:
                for term in unique_terms[:2]:
                    try:
                        vhits = await self.search_pixabay_videos(term, count=3)
                        if vhits:
                            v_dict = vhits[0].get("videos", {})
                            v_info = v_dict.get("medium") or v_dict.get("large") or v_dict.get("small")
                            if v_info and v_info.get("url"):
                                v_url = v_info["url"]
                                v_hash = hashlib.md5(v_url.encode()).hexdigest()
                                raw_v_path = self.cache_dir / f"raw_vid_{v_hash}.mp4"
                                await self.download_video(v_url, raw_v_path)
                                if raw_v_path.exists() and raw_v_path.stat().st_size > 10000:
                                    clip = await self.create_clip_from_video(
                                        raw_v_path, duration=duration, width=width, height=height
                                    )
                                    logger.info(f"Segment {idx + 1}/{len(segments)}: Using Pixabay stock video for '{term}'")
                                    break
                    except Exception as e:
                        logger.warning(f"Video search error for '{term}': {e}")

            # -------------------------------------------------------------
            # Tier 2: Search Pixabay Stock Photos -> Ken Burns Motion Clip
            # -------------------------------------------------------------
            if not clip and self.pixabay_api_key:
                for term in unique_terms:
                    try:
                        phits = await self.search_pixabay_photos(term, count=4)
                        if phits:
                            selected_photo = phits[idx % len(phits)]
                            img_url = selected_photo.get("largeImageURL") or selected_photo.get("webformatURL")
                            if img_url:
                                img_hash = hashlib.md5(img_url.encode()).hexdigest()
                                img_path = self.cache_dir / f"pix_{img_hash}.jpg"
                                await self.download_image(img_url, img_path)
                                if img_path.exists() and img_path.stat().st_size > 5000:
                                    clip = await self.create_motion_clip_from_image(
                                        img_path,
                                        duration=duration,
                                        width=width,
                                        height=height,
                                        direction_idx=idx
                                    )
                                    logger.info(f"Segment {idx + 1}/{len(segments)}: Created Ken Burns motion clip from Pixabay photo for '{term}'")
                                    break
                    except Exception as e:
                        logger.warning(f"Photo search error for '{term}': {e}")

            # -------------------------------------------------------------
            # Tier 3: Broad Topic Pixabay Photo Fallback
            # -------------------------------------------------------------
            if not clip and topic_photo_hits:
                try:
                    selected_photo = topic_photo_hits[idx % len(topic_photo_hits)]
                    img_url = selected_photo.get("largeImageURL") or selected_photo.get("webformatURL")
                    if img_url:
                        img_hash = hashlib.md5(img_url.encode()).hexdigest()
                        img_path = self.cache_dir / f"pix_topic_{img_hash}.jpg"
                        await self.download_image(img_url, img_path)
                        if img_path.exists() and img_path.stat().st_size > 5000:
                            clip = await self.create_motion_clip_from_image(
                                img_path,
                                duration=duration,
                                width=width,
                                height=height,
                                direction_idx=idx
                            )
                            logger.info(f"Segment {idx + 1}/{len(segments)}: Using topic photo motion clip for segment")
                except Exception as e:
                    logger.warning(f"Topic photo fallback error: {e}")

            # -------------------------------------------------------------
            # Tier 5: Dynamic Animated Procedural Canvas (Never a blank black screen)
            # -------------------------------------------------------------
            if not clip:
                logger.warning(f"Segment {idx + 1}/{len(segments)}: Falling back to animated motion canvas")
                clip = self.generate_procedural_clip(duration=duration, width=width, height=height, index=idx)

            clips.append(clip)

        logger.info(f"Successfully generated {len(clips)} visual clips for video assembly.")
        return clips
