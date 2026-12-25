from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.config import get_settings
from app.database import get_db
from app.models import Project, ProjectStatus
from app.engine.script_generator import ScriptGenerator
from app.engine.tts_engine import TTSEngine
from app.engine.media_fetcher import MediaFetcher
from app.engine.subtitle_generator import SubtitleGenerator, StyleConfig
from app.engine.video_assembler import VideoAssembler, OutputConfig

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/generate", tags=["generate"])

class GenerateRequest(BaseModel):
    project_id: str
    voice_id: Optional[str] = None

class AudioGenerateRequest(BaseModel):
    project_id: str
    voice_id: Optional[str] = None

class VoiceInfo(BaseModel):
    voice_id: str
    name: str
    description: str

class PipelineResponse(BaseModel):
    status: str
    project_id: str
    script: Optional[str] = None
    audio_path: Optional[str] = None
    video_path: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

@router.get("/voices", response_model=List[VoiceInfo])
async def list_voices():
    """List available TTS voices, prioritizing humanized high-engagement voices."""
    curated_voices = [
        # Edge TTS (Free, Unlimited, Neural Human Pacing)
        VoiceInfo(voice_id="en-US-ChristopherNeural", name="Christopher (Edge TTS)", description="Viral Short-form Hook & Dynamic Narrator (Free Neural)"),
        VoiceInfo(voice_id="en-US-GuyNeural", name="Guy (Edge TTS)", description="Casual, Natural & Conversational American (Free Neural)"),
        VoiceInfo(voice_id="en-US-JennyNeural", name="Jenny (Edge TTS)", description="Warm, Crisp & Engaging Storyteller (Free Neural)"),
        VoiceInfo(voice_id="en-US-AriaNeural", name="Aria (Edge TTS)", description="Expressive, Confident Documentary Narration (Free Neural)"),
        VoiceInfo(voice_id="en-GB-RyanNeural", name="Ryan (Edge TTS)", description="Sophisticated British Accent & Cinematic Tone (Free Neural)"),
        VoiceInfo(voice_id="en-US-EricNeural", name="Eric (Edge TTS)", description="Fast-paced, Punchy Tech & Creator Tone (Free Neural)"),
        # ElevenLabs (Premium Cloned Voices)
        VoiceInfo(voice_id="pNInz6obpgDQGcFmaJgB", name="Adam (ElevenLabs)", description="Viral Hook & Dynamic Narration (Male)"),
        VoiceInfo(voice_id="ErXwobaYiN019PkySvjV", name="Antoni (ElevenLabs)", description="Energetic & Punchy Storyteller (Male)"),
        VoiceInfo(voice_id="EXAVITQu4vr4xnSDxMaL", name="Bella (ElevenLabs)", description="Expressive, Emotional & Conversational (Female)"),
        VoiceInfo(voice_id="TxGEqnHWrfWFTfGW9XjX", name="Josh (ElevenLabs)", description="Authentic, Deep & Casual Creator (Male)"),
        VoiceInfo(voice_id="21m00Tcm4TlvDq8ikWAM", name="Rachel (ElevenLabs)", description="Calm, Clear & Documentary (Female)"),
        VoiceInfo(voice_id="JBFqnCBsd6RMkjVDRZzb", name="George (ElevenLabs)", description="Captivating British Narration (Male)"),
        VoiceInfo(voice_id="yoZ06aMxZJJ28mfd3POQ", name="Sam (ElevenLabs)", description="Dynamic & Confident Announcer (Male)"),
    ]
    curated_ids = {v.voice_id for v in curated_voices}
    
    tts = TTSEngine()
    try:
        remote_voices = await tts.list_voices()
        if remote_voices:
            for v in remote_voices:
                vid = v.get("voice_id")
                vname = v.get("name")
                if vid and vid not in curated_ids and vid != "mock_voice_1":
                    curated_voices.append(
                        VoiceInfo(
                            voice_id=vid,
                            name=vname or "ElevenLabs Voice",
                            description="Custom ElevenLabs Voice"
                        )
                    )
                    curated_ids.add(vid)
    except Exception as e:
        logger.warning(f"Could not load remote voices from ElevenLabs: {e}")

    return curated_voices

@router.post("/script")
async def generate_script(req: GenerateRequest, db: AsyncSession = Depends(get_db)):
    """Generate script for a project using Gemini."""
    project = await db.get(Project, req.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    project.status = ProjectStatus.SCRIPTING
    await db.commit()

    try:
        platforms = [p.value if hasattr(p, "value") else str(p) for p in (project.target_platforms or ["youtube", "tiktok"])]
        style_str = project.style.value if hasattr(project.style, "value") else str(project.style)

        generator = ScriptGenerator()
        result = await generator.generate_script(
            prompt=project.prompt,
            style=style_str,
            platforms=platforms,
        )

        project.script = result.script_text
        meta = {
            "segments": [s.model_dump() for s in result.segments],
            "platform_metadata": result.platform_metadata,
        }
        project.metadata_ = meta
        project.status = ProjectStatus.READY
        await db.commit()
        await db.refresh(project)

        return {
            "status": "success",
            "project_id": project.id,
            "script": result.script_text,
            "segments": meta["segments"],
            "platform_metadata": result.platform_metadata,
        }
    except Exception as e:
        logger.error(f"Error generating script: {e}")
        project.status = ProjectStatus.FAILED
        project.error_message = str(e)
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Failed to generate script: {e}")

@router.post("/audio")
async def generate_audio(req: AudioGenerateRequest, db: AsyncSession = Depends(get_db)):
    """Generate TTS voiceover audio using ElevenLabs."""
    project = await db.get(Project, req.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if not project.script:
        raise HTTPException(status_code=400, detail="Project does not have a script yet. Generate a script first.")

    project.status = ProjectStatus.GENERATING_AUDIO
    await db.commit()

    settings = get_settings()
    project_dir = settings.media_path / project.id
    project_dir.mkdir(parents=True, exist_ok=True)
    audio_file = project_dir / "voiceover.mp3"

    try:
        tts = TTSEngine()
        voice_id = req.voice_id or "pNInz6obpgDQGcFmaJgB"
        audio_path, duration = await tts.generate_speech(project.script, voice_id, audio_file)

        project.audio_path = f"/media/{project.id}/voiceover.mp3"
        project.status = ProjectStatus.READY
        await db.commit()
        await db.refresh(project)

        return {
            "status": "success",
            "project_id": project.id,
            "audio_path": project.audio_path,
            "duration": duration,
        }
    except Exception as e:
        logger.error(f"Error generating audio: {e}")
        project.status = ProjectStatus.FAILED
        project.error_message = str(e)
        await db.commit()
        raise HTTPException(status_code=500, detail=f"Failed to generate audio: {e}")

def extract_fallback_segments(script_text: str, target_duration: float = 60.0) -> List[Dict[str, Any]]:
    """
    Parses script text into balanced timed segments with keywords
    if structured segments were missing or lost.
    """
    import re
    raw_sentences = [s.strip() for s in re.split(r'[.!?\n]+', script_text) if s.strip()]
    if not raw_sentences:
        raw_sentences = [script_text]

    total_words = sum(len(s.split()) for s in raw_sentences)
    wps = max(total_words / max(target_duration, 15.0), 2.2)

    segments = []
    chunk = []
    chunk_words = 0

    for s in raw_sentences:
        words = s.split()
        chunk.append(s)
        chunk_words += len(words)
        est = chunk_words / wps
        if est >= 4.5 or s == raw_sentences[-1]:
            text = " ".join(chunk)
            clean = [w.lower() for w in re.findall(r'[a-zA-Z]{3,}', text)]
            stopwords = {"the", "and", "for", "that", "this", "with", "have", "from", "they", "will", "what", "when", "where", "into", "their", "about", "which", "could", "would", "then", "been", "there", "because", "these", "some"}
            kws = [w for w in clean if w not in stopwords][:3]
            segments.append({
                "text": text,
                "duration_seconds": round(max(est, 4.0), 1),
                "keywords": kws or ["cinematic", "visual"]
            })
            chunk = []
            chunk_words = 0

    return segments

@router.post("/pipeline", response_model=PipelineResponse)
async def run_pipeline(req: GenerateRequest, db: AsyncSession = Depends(get_db)):
    """
    Executes the full automated pipeline end-to-end:
    Script (Gemini) -> Voiceover (Edge TTS / ElevenLabs) -> Media Fetching -> Subtitles -> Assembled Video.
    """
    project = await db.get(Project, req.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    settings = get_settings()
    project_dir = settings.media_path / project.id
    project_dir.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Script Generation (if not already generated or segments missing)
        segments = (project.metadata_ or {}).get("segments", [])
        if not project.script or not segments:
            project.status = ProjectStatus.SCRIPTING
            await db.commit()
            
            platforms = [p.value if hasattr(p, "value") else str(p) for p in (project.target_platforms or ["youtube", "tiktok"])]
            style_str = project.style.value if hasattr(project.style, "value") else str(project.style)
            
            target_dur = int((project.metadata_ or {}).get("target_duration", 60))
            script_gen = ScriptGenerator()
            script_result = await script_gen.generate_script(
                project.prompt, style_str, platforms, target_duration=target_dur
            )
            project.script = script_result.script_text
            meta = dict(project.metadata_ or {})
            meta["segments"] = [s.model_dump() for s in script_result.segments]
            meta["platform_metadata"] = script_result.platform_metadata
            project.metadata_ = meta
            flag_modified(project, "metadata_")
            await db.commit()

        # Fallback segmentation guarantee: if segments list is still empty, segment the script text
        segments = (project.metadata_ or {}).get("segments", [])
        if not segments and project.script:
            target_dur = int((project.metadata_ or {}).get("target_duration", 60))
            segments = extract_fallback_segments(project.script, target_duration=target_dur)
            meta = dict(project.metadata_ or {})
            meta["segments"] = segments
            project.metadata_ = meta
            flag_modified(project, "metadata_")
            await db.commit()

        # 2. Voiceover (Edge TTS / ElevenLabs)
        project.status = ProjectStatus.GENERATING_AUDIO
        await db.commit()

        audio_file = project_dir / "voiceover.mp3"
        tts = TTSEngine()
        voice_id = req.voice_id or "en-US-ChristopherNeural"
        _, audio_dur = await tts.generate_speech(project.script, voice_id, audio_file)
        project.audio_path = f"/media/{project.id}/voiceover.mp3"
        await db.commit()

        # 3. Media & Subtitles & Video Assembly
        project.status = ProjectStatus.FETCHING_MEDIA
        await db.commit()

        segments = (project.metadata_ or {}).get("segments", [])
        if not segments and project.script:
            segments = extract_fallback_segments(project.script, target_duration=audio_dur)
            meta = dict(project.metadata_ or {})
            meta["segments"] = segments
            project.metadata_ = meta
            flag_modified(project, "metadata_")
            await db.commit()

        # Rescale segment durations proportionally to match exact voiceover duration
        total_seg_dur = sum(float(s.get("duration_seconds", 5.0) or 5.0) for s in segments)
        if total_seg_dur > 0 and audio_dur > 0:
            scale = audio_dur / total_seg_dur
            for s in segments:
                orig_d = float(s.get("duration_seconds", 5.0) or 5.0)
                s["duration_seconds"] = round(max(orig_d * scale, 3.5), 1)

        class SimpleSegment:
            def __init__(self, data):
                self.text = data.get("text", "")
                self.duration_seconds = float(data.get("duration_seconds", 5.0) or 5.0)
                self.keywords = data.get("keywords", [])

        seg_objects = [SimpleSegment(s) for s in segments]
        logger.info(f"Fetching media clips for {len(seg_objects)} segment(s) totaling {sum(s.duration_seconds for s in seg_objects):.1f}s (audio: {audio_dur:.1f}s)...")
        media_fetcher = MediaFetcher()
        clips = await media_fetcher.fetch_media_for_segments(
            seg_objects, orientation="portrait", topic=project.prompt
        )

        # Generate Subtitles
        project.status = ProjectStatus.ASSEMBLING
        await db.commit()

        timestamps = await tts.get_word_timestamps(audio_file, project.script)
        sub_file = project_dir / "subtitles.ass"
        sub_gen = SubtitleGenerator()
        sub_gen.generate_ass(timestamps, sub_file, StyleConfig(animation="karaoke"))

        # Assemble Video (using resolved FFmpeg binary)
        import shutil
        from app.engine.media_fetcher import get_ffmpeg_binary
        ffmpeg_bin = get_ffmpeg_binary()
        if (shutil.which("ffmpeg") or os.path.exists(ffmpeg_bin)) and clips:
            assembler = VideoAssembler()
            out_cfg = OutputConfig(width=1080, height=1920, fps=30, aspect_ratio="9:16")
            output_file = assembler.assemble(
                project_id=project.id,
                segments=seg_objects,
                media_clips=clips,
                audio_path=audio_file,
                subtitle_path=sub_file,
                output_config=out_cfg
            )
            project.video_path = f"/media/{project.id}/output.mp4"
        else:
            logger.info("FFmpeg not found or no clips; audio and script ready.")

        project.status = ProjectStatus.READY
        await db.commit()
        await db.refresh(project)

        return PipelineResponse(
            status="success",
            project_id=project.id,
            script=project.script,
            audio_path=project.audio_path,
            video_path=project.video_path,
            metadata=project.metadata_,
        )

    except Exception as e:
        logger.error(f"Error in generation pipeline: {e}")
        try:
            await db.rollback()
            p = await db.get(Project, req.project_id)
            if p:
                p.status = ProjectStatus.FAILED
                p.error_message = str(e)
                await db.commit()
        except Exception:
            pass
        raise HTTPException(status_code=500, detail=f"Generation pipeline failed: {e}")
