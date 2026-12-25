from __future__ import annotations

import json
import logging
import asyncio
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from app.config import get_settings

logger = logging.getLogger(__name__)

class ScriptSegment(BaseModel):
    text: str = Field(description="The spoken text for this segment.")
    duration_seconds: float = Field(description="Estimated duration in seconds.")
    keywords: List[str] = Field(description="Keywords for stock footage search.")

class GeneratedScript(BaseModel):
    script_text: str = Field(description="The full script text.")
    segments: List[ScriptSegment] = Field(description="List of timed segments.")
    platform_metadata: Dict[str, Dict[str, Any]] = Field(description="Metadata per platform (title, description, tags, hashtags).")

class ScriptGenerator:
    """Generates video scripts using Gemini API."""
    
    def __init__(self):
        self.settings = get_settings()
        self.client = genai.Client(api_key=self.settings.gemini_api_key)
        self.model = getattr(self.settings, "gemini_model", "gemini-3.8-flash")

    async def generate_script(
        self, 
        prompt: str, 
        style: str, 
        platforms: List[str],
        target_duration: int = 60,
        max_retries: int = 3
    ) -> GeneratedScript:
        """
        Generates a script optimized for short-form or long-form video.
        Uses exponential backoff for retries.
        """
        min_words = int(target_duration * 2.2)
        max_words = int(target_duration * 2.6)
        num_segments = max(4, int(target_duration / 6.0))
        
        system_instruction = (
            f"You are a master short-form viral video producer and professional voiceover director. "
            f"Generate a compelling video script in {style} style tailored for {', '.join(platforms)}. "
            "PACING & VOICE HUMANIZATION RULES:\n"
            "1. FIRST 3 SECONDS: Start with an irresistible, pattern-interrupting hook that instantly grabs attention.\n"
            "2. NATURAL SPOKEN CADENCE: Write for the human ear, NOT for reading. Use punchy, conversational sentences (8-14 words max).\n"
            "3. EXPRESSIVE PUNCTUATION: Strategically use em-dashes (—), ellipses (...), and question marks to create dramatic micro-pauses, emphasis, and breath marks for the voiceover artist.\n"
            "4. NO AI CLICHÉS: NEVER use robotic phrases like 'In today's fast-paced world', 'Have you ever wondered', 'Furthermore', 'In conclusion', or 'Let's dive in'. Jump straight into the story or insight.\n"
            "5. VISUAL KEYWORDS FOR AI SCENE GENERATION: For each segment, output 2-3 simple, concrete, literal physical nouns or actions directly depicting the scene (e.g. for sleep/falling: ['sleeping bed', 'falling cliff', 'dark bedroom', 'clock waking up']; for history: ['ancient greek statue', 'gladiator sword fight', 'burning ruins']). These keywords are used to self-generate AI images and B-roll.\n"
            f"6. DURATION & PACING: Target approximately {target_duration} seconds total spoken duration ({min_words}-{max_words} words). "
            f"Divide the narrative into {num_segments} distinct timed segments, where each segment duration_seconds is between 4.0 and 8.0 seconds, summing up to approximately {target_duration} seconds total.\n"
            "Output valid JSON strictly matching the schema: "
            "{'script_text': '...', 'segments': [{'text': '...', 'duration_seconds': 5.0, 'keywords': ['keyword1', 'keyword2']}], "
            "'platform_metadata': {'youtube': {'title': '...', 'description': '...', 'tags': ['...'], 'hashtags': ['...']}, "
            "'tiktok': {'caption': '...', 'hashtags': ['...']}, 'twitter': {'tweet_text': '...', 'hashtags': ['...']}}}"
        )

        models_to_try = [
            self.model,
            "gemini-3.5-flash",
            "gemini-3.5-flash-lite",
            "gemini-flash-lite-latest",
            "gemini-3.8-flash"
        ]
        # De-duplicate preserving order
        seen = set()
        deduped_models = []
        for m in models_to_try:
            if m and m not in seen:
                seen.add(m)
                deduped_models.append(m)

        last_error = None
        for model_name in deduped_models:
            for attempt in range(max_retries):
                try:
                    logger.info(f"Generating script using model: {model_name} (attempt {attempt + 1})")
                    if hasattr(self.client, 'aio'):
                        response = await self.client.aio.models.generate_content(
                            model=model_name,
                            contents=prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction,
                                response_mime_type="application/json",
                            )
                        )
                    else:
                        response = await asyncio.to_thread(
                            self.client.models.generate_content,
                            model=model_name,
                            contents=prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction,
                                response_mime_type="application/json",
                            )
                        )
                    
                    content = response.text.strip()
                    if content.startswith("```json"):
                        content = content[7:]
                    elif content.startswith("```"):
                        content = content[3:]
                    if content.endswith("```"):
                        content = content[:-3]
                    content = content.strip()

                    data = json.loads(content)
                    return GeneratedScript(**data)
                except Exception as e:
                    last_error = e
                    logger.warning(f"Error generating script with {model_name} (attempt {attempt + 1}/{max_retries}): {e}")
                    # If model not found or quota exhausted on this model, switch to next model immediately
                    err_str = str(e)
                    if any(term in err_str for term in ["404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED", "quota"]):
                        logger.info(f"Switching from {model_name} due to quota/availability: {err_str[:120]}")
                        break
                    await asyncio.sleep(2 ** attempt)

        raise RuntimeError(f"Failed to generate script after trying models {deduped_models}: {last_error}")
