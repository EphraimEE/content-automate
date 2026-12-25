"""Application configuration via Pydantic Settings.

Reads from environment variables and/or a .env file.
"""

from __future__ import annotations

import json
from pathlib import Path
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for Content Autopilot."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Database ──────────────────────────────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./content_autopilot.db"

    # ── Redis / Celery ────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ── AI APIs ───────────────────────────────────────────────────────
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash"
    elevenlabs_api_key: str = ""
    pexels_api_key: str = ""
    pixabay_api_key: str = ""

    # ── YouTube OAuth ─────────────────────────────────────────────────
    youtube_client_id: str = ""
    youtube_client_secret: str = ""
    youtube_redirect_uri: str = "http://localhost:8000/api/platforms/youtube/callback"

    # ── TikTok OAuth ──────────────────────────────────────────────────
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""
    tiktok_redirect_uri: str = "http://localhost:8000/api/platforms/tiktok/callback"

    # ── X / Twitter OAuth ─────────────────────────────────────────────
    twitter_client_id: str = ""
    twitter_client_secret: str = ""
    twitter_redirect_uri: str = "http://localhost:8000/api/platforms/twitter/callback"

    # ── App ───────────────────────────────────────────────────────────
    app_secret_key: str = "63628db769049163301c21fa651612c4153efe389a8d5fa07f3e111119d82471"
    app_base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:5173"
    cors_origins: str = '["http://localhost:5173"]'
    api_key: str = ""

    # ── Media Storage ─────────────────────────────────────────────────
    media_dir: str = "./media"

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse CORS origins from JSON string."""
        try:
            return json.loads(self.cors_origins)
        except (json.JSONDecodeError, TypeError):
            return ["http://localhost:5173"]

    @property
    def media_path(self) -> Path:
        """Resolved media directory path."""
        p = Path(self.media_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
