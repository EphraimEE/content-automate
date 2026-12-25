"""FastAPI application entry point."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text

from app.api import analytics, generate, platforms, projects, publish, schedule
from app.config import get_settings
from app.database import async_session_factory, init_db
from app.models import PlatformAccount
from app.security import encrypt_value, verify_request_security

logger = logging.getLogger(__name__)


async def _migrate_tokens_at_rest() -> None:
    """Ensure any legacy plaintext tokens or connected_token_* placeholders in SQLite are encrypted."""
    async with async_session_factory() as db:
        raw_rows = (
            await db.execute(
                text("SELECT id, platform, access_token, refresh_token FROM platform_accounts")
            )
        ).fetchall()
        updated = 0
        for row_id, plat, raw_access, raw_refresh in raw_rows:
            acc = await db.get(PlatformAccount, row_id)
            if not acc:
                continue
            plain_access = acc.access_token or ""
            if plain_access.startswith("connected_token_"):
                plain_access = f"tag_only_{str(plat).lower()}"
            needs_reencrypt = (
                (raw_access and not str(raw_access).startswith("gAAAA"))
                or (raw_refresh and not str(raw_refresh).startswith("gAAAA"))
                or (acc.access_token != plain_access)
            )
            if needs_reencrypt:
                await db.execute(
                    text(
                        "UPDATE platform_accounts SET access_token = :at, refresh_token = :rt WHERE id = :id"
                    ),
                    {
                        "at": encrypt_value(plain_access),
                        "rt": encrypt_value(acc.refresh_token) if acc.refresh_token else None,
                        "id": row_id,
                    },
                )
                updated += 1
        if updated:
            await db.commit()
            logger.info(f"Encrypted {updated} platform account token record(s) at rest with Fernet.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown lifecycle hook."""
    settings = get_settings()
    settings.media_path.mkdir(parents=True, exist_ok=True)
    await init_db()
    await _migrate_tokens_at_rest()

    from app.scheduler.runner import scheduler_background_loop

    scheduler_task = asyncio.create_task(scheduler_background_loop())
    try:
        yield
    finally:
        scheduler_task.cancel()
        try:
            await scheduler_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="Content Autopilot",
    description="AI-powered content generation & multi-platform publishing",
    version="0.1.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    """Enforce localhost-only or API_KEY access on /api and /media, and attach security headers."""
    if request.method != "OPTIONS" and (
        request.url.path.startswith("/api") or request.url.path.startswith("/media")
    ):
        try:
            await verify_request_security(request)
        except Exception as exc:
            status_code = getattr(exc, "status_code", 403)
            detail = getattr(exc, "detail", "Access denied")
            return JSONResponse(status_code=status_code, content={"detail": detail})

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


# ── CORS ──────────────────────────────────────────────────────────────
settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key"],
)

# ── Static file serving for generated media ───────────────────────────
settings.media_path.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")

# ── API Routes ────────────────────────────────────────────────────────
_api_deps = [Depends(verify_request_security)]
app.include_router(projects.router, prefix="/api", dependencies=_api_deps)
app.include_router(generate.router, prefix="/api", dependencies=_api_deps)
app.include_router(schedule.router, prefix="/api", dependencies=_api_deps)
app.include_router(publish.router, prefix="/api", dependencies=_api_deps)
app.include_router(platforms.router, prefix="/api", dependencies=_api_deps)
app.include_router(analytics.router, prefix="/api", dependencies=_api_deps)


@app.get("/api/health")
async def health_check():
    """Simple health check endpoint."""
    return {"status": "ok", "version": "0.1.0"}
