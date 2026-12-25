"""Tests for engine modules (TTS, Subtitles, Formatters)."""

import pytest
from pathlib import Path
from app.engine.tts_engine import TTSEngine, WordTimestamp
from app.engine.subtitle_generator import SubtitleGenerator, StyleConfig
from app.formatter import get_formatter, YouTubeFormatter, TikTokFormatter, TwitterFormatter

@pytest.mark.asyncio
async def test_tts_engine_mock_fallback(tmp_path):
    """Test TTSEngine falls back gracefully to offline mock when API key is unset."""
    engine = TTSEngine()
    output_file = tmp_path / "test_audio.mp3"
    
    path, duration = await engine.generate_speech(
        text="Hello world, this is an automated video test.",
        voice_id="mock_voice",
        output_path=output_file
    )
    assert path.exists()
    assert duration > 0

    timestamps = await engine.get_word_timestamps(path, "Hello world test")
    assert len(timestamps) == 3
    assert timestamps[0]["word"] == "Hello"

def test_subtitle_generator_srt(tmp_path):
    """Test generating standard SRT subtitle files."""
    generator = SubtitleGenerator()
    output_file = tmp_path / "subtitles.srt"
    
    timestamps = [
        {"word": "Welcome", "start": 0.0, "end": 0.5},
        {"word": "to", "start": 0.5, "end": 0.8},
        {"word": "Content", "start": 0.8, "end": 1.2},
        {"word": "Autopilot", "start": 1.2, "end": 2.0},
    ]
    
    srt_path = generator.generate_srt(timestamps, output_file, words_per_line=2)
    assert Path(srt_path).exists()
    content = Path(srt_path).read_text()
    assert "Welcome to" in content
    assert "Content Autopilot" in content
    assert "00:00:00,000 -->" in content

def test_subtitle_generator_ass(tmp_path):
    """Test generating styled ASS subtitle files."""
    generator = SubtitleGenerator()
    output_file = tmp_path / "subtitles.ass"
    
    timestamps = [
        {"word": "Testing", "start": 0.0, "end": 0.5},
        {"word": "karaoke", "start": 0.5, "end": 1.0},
    ]
    
    style = StyleConfig(font_name="Arial", font_size=28, animation="karaoke")
    ass_path = generator.generate_ass(timestamps, output_file, style)
    assert Path(ass_path).exists()
    content = Path(ass_path).read_text()
    assert "[Script Info]" in content
    assert "[V4+ Styles]" in content
    assert "Dialogue:" in content

def test_platform_formatters():
    """Test platform formatter factory and specs."""
    yt_formatter = get_formatter("youtube")
    assert isinstance(yt_formatter, YouTubeFormatter)
    assert yt_formatter.platform_spec.resolution in ("1920x1080", "1080x1920")

    tt_formatter = get_formatter("tiktok")
    assert isinstance(tt_formatter, TikTokFormatter)
    assert tt_formatter.platform_spec.resolution == "1080x1920"

    tw_formatter = get_formatter("twitter")
    assert isinstance(tw_formatter, TwitterFormatter)
    assert tw_formatter.platform_spec.max_duration_seconds == 140
