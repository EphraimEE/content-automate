from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class StyleConfig:
    font_name: str = "Arial"
    font_size: int = 24
    primary_color: str = "&H00FFFFFF" # BGR
    outline_color: str = "&H00000000"
    position: str = "center" # top, center, bottom
    animation: str = "karaoke" # none, highlight, karaoke

class SubtitleGenerator:
    """Subtitle generation for SRT and ASS formats."""
    
    def __init__(self):
        pass
        
    def _format_time_srt(self, seconds: float) -> str:
        """Formats time for SRT files (HH:MM:SS,mmm)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def _format_time_ass(self, seconds: float) -> str:
        """Formats time for ASS files (H:MM:SS.cc)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        centis = int((seconds % 1) * 100)
        return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"

    def generate_srt(self, word_timestamps: List[Dict[str, Any]], output_path: str | Path, words_per_line: int = 5) -> Path:
        """Creates SRT subtitle file."""
        output_path = Path(output_path)
        lines = []
        
        for i in range(0, len(word_timestamps), words_per_line):
            chunk = word_timestamps[i:i+words_per_line]
            if not chunk:
                continue
                
            start_time = self._format_time_srt(chunk[0]["start"])
            end_time = self._format_time_srt(chunk[-1]["end"])
            text = " ".join(w["word"] for w in chunk)
            
            lines.append(str(i // words_per_line + 1))
            lines.append(f"{start_time} --> {end_time}")
            lines.append(text)
            lines.append("")
            
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            
        logger.info(f"Generated SRT at {output_path}")
        return output_path

    def generate_ass(self, word_timestamps: List[Dict[str, Any]], output_path: str | Path, style_config: StyleConfig) -> Path:
        """Creates ASS subtitle file with animated word-by-word highlighting."""
        output_path = Path(output_path)
        
        alignment = 2 # default bottom center
        if style_config.position == "top":
            alignment = 8
        elif style_config.position == "center":
            alignment = 5
            
        header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{style_config.font_name},{style_config.font_size},{style_config.primary_color},&H000000FF,{style_config.outline_color},&H80000000,-1,0,0,0,100,100,0,0,1,2,0,{alignment},10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        lines = [header]
        words_per_line = 5
        
        for i in range(0, len(word_timestamps), words_per_line):
            chunk = word_timestamps[i:i+words_per_line]
            if not chunk:
                continue
                
            start_time = self._format_time_ass(chunk[0]["start"])
            end_time = self._format_time_ass(chunk[-1]["end"])
            
            if style_config.animation == "karaoke":
                k_text = ""
                for w in chunk:
                    duration_cs = int((w["end"] - w["start"]) * 100)
                    k_text += f"{{\\k{duration_cs}}}{w['word']} "
                text = k_text.strip()
            else:
                text = " ".join(w["word"] for w in chunk)
                
            lines.append(f"Dialogue: 0,{start_time},{end_time},Default,,0,0,0,,{text}")
            
        with open(output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
            
        logger.info(f"Generated ASS at {output_path}")
        return output_path
