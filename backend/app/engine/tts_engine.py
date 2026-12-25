from __future__ import annotations

import logging
import asyncio
import os
import shutil
import subprocess
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.config import get_settings

try:
    from elevenlabs.client import AsyncElevenLabs
    ELEVENLABS_AVAILABLE = True
except ImportError:
    ELEVENLABS_AVAILABLE = False

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

logger = logging.getLogger(__name__)

class WordTimestamp:
    """Word-level timing information for subtitle generation."""
    def __init__(self, word: str, start: float, end: float):
        self.word = word
        self.start = start
        self.end = end

    def to_dict(self) -> Dict[str, Any]:
        return {"word": self.word, "start": self.start, "end": self.end}

class TTSEngine:
    """Multi-engine TTS supporting Edge TTS (free, neural, humanized) and ElevenLabs."""

    def __init__(self):
        self.settings = get_settings()
        self.api_key = self.settings.elevenlabs_api_key
        if ELEVENLABS_AVAILABLE and self.api_key:
            self.client = AsyncElevenLabs(api_key=self.api_key)
        else:
            self.client = None

    async def list_voices(self) -> List[Dict[str, str]]:
        """Returns available voices from ElevenLabs if configured."""
        if not self.api_key or not self.client:
            return []
        
        try:
            import httpx
            async with httpx.AsyncClient(timeout=10.0) as http_client:
                resp = await http_client.get(
                    "https://api.elevenlabs.io/v1/voices",
                    headers={"xi-api-key": self.api_key},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    voices = data.get("voices", [])
                    if voices:
                        return [{"voice_id": v["voice_id"], "name": v["name"]} for v in voices]
        except Exception as e:
            logger.warning(f"Could not load ElevenLabs account voices: {e}")

        return []

    async def _get_audio_duration(self, audio_path: Path, text: str) -> float:
        """Determines the audio duration using FFmpeg metadata or bitrate calculation."""
        try:
            import imageio_ffmpeg
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            proc = await asyncio.create_subprocess_exec(
                ffmpeg_exe, "-i", str(audio_path), "-hide_banner",
                stderr=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE
            )
            _, stderr = await proc.communicate()
            err_str = stderr.decode()
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", err_str)
            if m:
                hours, mins, secs = float(m.group(1)), float(m.group(2)), float(m.group(3))
                return round(hours * 3600 + mins * 60 + secs, 2)
        except Exception:
            pass

        try:
            size = audio_path.stat().st_size
            if size > 1000:
                return max(round(size / 16000.0, 2), 2.0)
        except Exception:
            pass

        return max(round(len(text) / 14.0, 2), 3.0)

    async def _generate_edge_tts(self, text: str, voice_id: str, output_path: Path) -> tuple[Path, float]:
        """Generates speech using Microsoft Edge Neural TTS (fast, free, humanized pacing)."""
        voice = voice_id if voice_id and voice_id.startswith("en-") else "en-US-ChristopherNeural"
        clean_text = " ".join(text.split())
        logger.info(f"Generating speech with Edge TTS neural voice: {voice}")

        communicate = edge_tts.Communicate(clean_text, voice)
        with open(output_path, "wb") as f:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])

        duration = await self._get_audio_duration(output_path, text)
        logger.info(f"Edge TTS synthesis complete ({output_path.stat().st_size} bytes, duration ~{duration}s)")
        return output_path, duration

    async def _generate_local_speech(self, text: str, output_path: Path) -> tuple[Path, float]:
        """Generates spoken audio on macOS using native system speech tools."""
        logger.info("Using local macOS speech engine for voiceover synthesis...")
        clean_text = " ".join(text.split())
        aiff_file = output_path.with_suffix(".aiff")
        
        try:
            proc = await asyncio.create_subprocess_exec(
                "/usr/bin/say", "-o", str(aiff_file), clean_text,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            await proc.communicate()
            
            if aiff_file.exists() and aiff_file.stat().st_size > 0:
                try:
                    import imageio_ffmpeg
                    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
                except Exception:
                    ffmpeg_exe = shutil.which("ffmpeg")

                if ffmpeg_exe:
                    conv = await asyncio.create_subprocess_exec(
                        ffmpeg_exe, "-y", "-i", str(aiff_file),
                        "-codec:a", "libmp3lame", "-b:a", "128k",
                        str(output_path),
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE
                    )
                    await conv.communicate()
                    if aiff_file.exists():
                        aiff_file.unlink()
                    duration = await self._get_audio_duration(output_path, text)
                    return output_path, duration
                    
                if output_path.exists():
                    output_path.unlink()
                os.replace(aiff_file, output_path)
                duration = await self._get_audio_duration(output_path, text)
                return output_path, duration
        except Exception as err:
            logger.warning(f"Local speech synthesis failed: {err}")
            
        output_path.write_bytes(b"fallback voiceover")
        return output_path, max(len(text) / 15.0, 3.0)

    async def generate_speech(self, text: str, voice_id: Optional[str], output_path: str | Path) -> tuple[Path, float]:
        """Generates audio file and returns the path and duration."""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        target_voice = voice_id or "en-US-ChristopherNeural"

        # 1. If voice_id is Edge TTS (starts with 'en-'), use Edge TTS directly
        if target_voice.startswith("en-") and EDGE_TTS_AVAILABLE:
            try:
                return await self._generate_edge_tts(text, target_voice, output_path)
            except Exception as e:
                logger.warning(f"Edge TTS direct synthesis failed: {e}. Trying fallbacks...")

        # 2. If ElevenLabs voice requested and API key is present, attempt ElevenLabs
        if self.api_key and not target_voice.startswith("en-"):
            models_to_try = ["eleven_multilingual_v2", "eleven_turbo_v2_5", "eleven_flash_v2_5"]
            voice_settings_options = [
                {
                    "stability": 0.38,
                    "similarity_boost": 0.80,
                    "style": 0.30,
                    "use_speaker_boost": True,
                },
                {
                    "stability": 0.45,
                    "similarity_boost": 0.75,
                },
                None,
            ]

            try:
                import httpx
                async with httpx.AsyncClient(timeout=60.0) as http_client:
                    for model_id in models_to_try:
                        for vs in voice_settings_options:
                            logger.info(f"Attempting ElevenLabs synthesis: voice={target_voice}, model={model_id}")
                            payload: Dict[str, Any] = {
                                "text": text,
                                "model_id": model_id,
                            }
                            if vs is not None:
                                payload["voice_settings"] = vs

                            resp = await http_client.post(
                                f"https://api.elevenlabs.io/v1/text-to-speech/{target_voice}",
                                params={"output_format": "mp3_44100_128"},
                                headers={
                                    "xi-api-key": self.api_key,
                                    "Content-Type": "application/json",
                                },
                                json=payload,
                            )

                            if resp.status_code == 200 and len(resp.content) > 0:
                                output_path.write_bytes(resp.content)
                                duration = await self._get_audio_duration(output_path, text)
                                logger.info(f"ElevenLabs TTS succeeded ({len(resp.content)} bytes, ~{duration}s)")
                                return output_path, duration

                            if resp.status_code == 400 and ("voice_settings" in resp.text or "style" in resp.text):
                                continue
            except Exception as e:
                logger.warning(f"ElevenLabs synthesis error: {e}")

        # 3. Fallback to Edge TTS if available (crystal clear neural audio, free)
        if EDGE_TTS_AVAILABLE:
            try:
                edge_fallback_voice = "en-US-JennyNeural" if target_voice in ("EXAVITQu4vr4xnSDxMaL", "21m00Tcm4TlvDq8ikWAM") else "en-US-ChristopherNeural"
                logger.info(f"Using Edge TTS neural fallback voice: {edge_fallback_voice}")
                return await self._generate_edge_tts(text, edge_fallback_voice, output_path)
            except Exception as e:
                logger.warning(f"Edge TTS fallback failed: {e}")

        # 4. Final fallback to native macOS system voice
        return await self._generate_local_speech(text, output_path)

    async def get_word_timestamps(self, audio_path: str | Path, text: str) -> List[Dict[str, Any]]:
        """Returns synchronized word-level timestamps based on actual audio duration."""
        words = text.split()
        if not words:
            return []

        duration = await self._get_audio_duration(Path(audio_path), text)
        
        # Proportional character distribution for natural word timing
        total_chars = max(sum(len(w) for w in words), 1)
        # Allocate 85% of time to words, 15% to inter-word pauses
        word_time_pool = duration * 0.88
        pause_pool = duration * 0.12
        pause_per_word = pause_pool / max(len(words) - 1, 1)

        timestamps = []
        current_time = 0.0

        for idx, word in enumerate(words):
            word_dur = (len(word) / total_chars) * word_time_pool
            # Minimum duration 0.15s per word
            word_dur = max(word_dur, 0.15)
            timestamps.append({
                "word": word,
                "start": round(current_time, 2),
                "end": round(current_time + word_dur, 2)
            })
            current_time += word_dur + pause_per_word

        return timestamps
