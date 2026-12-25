from __future__ import annotations

import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models import Platform, PlatformAccount

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/platforms", tags=["platforms"])


class AccountResponse(BaseModel):
    id: str
    platform: Platform
    account_name: str
    is_active: bool
    oauth_connected: bool = False
    auth_mode: str = "tag_only"

    model_config = ConfigDict(from_attributes=True)


class AuthRedirect(BaseModel):
    url: str


class ConnectRequest(BaseModel):
    account_name: str = Field(..., min_length=1, max_length=100)


@router.get("/", response_model=List[AccountResponse])
async def list_accounts(db: AsyncSession = Depends(get_db)):
    """List all platform accounts with OAuth vs tag-only status."""
    query = select(PlatformAccount)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/{platform}/connect", response_model=AccountResponse)
async def connect_account(platform: str, req: ConnectRequest, db: AsyncSession = Depends(get_db)):
    """Save a platform handle as a 'tag_only' label (does NOT grant OAuth upload authorization)."""
    try:
        plat_enum = Platform(platform)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unsupported platform {platform}")

    clean_name = req.account_name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Account handle or name is required")

    if plat_enum in (Platform.TWITTER, Platform.TIKTOK) and not clean_name.startswith("@"):
        clean_name = f"@{clean_name}"

    query = select(PlatformAccount).where(PlatformAccount.platform == plat_enum)
    result = await db.execute(query)
    account = result.scalars().first()

    if account:
        account.account_name = clean_name
        account.is_active = True
        # Preserve real OAuth token if already authorized; otherwise mark explicitly as tag_only
        if not account.oauth_connected:
            account.access_token = f"tag_only_{plat_enum.value}"
    else:
        account = PlatformAccount(
            platform=plat_enum,
            account_name=clean_name,
            access_token=f"tag_only_{plat_enum.value}",
            is_active=True,
        )
        db.add(account)

    await db.commit()
    await db.refresh(account)
    logger.info(
        f"Saved handle tag {account.account_name} for {platform} (auth_mode={account.auth_mode})"
    )
    return account


@router.delete("/{platform}", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_platform_direct(platform: str, db: AsyncSession = Depends(get_db)):
    """Disconnect platform by platform name directly."""
    try:
        plat_enum = Platform(platform)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unsupported platform {platform}")

    query = select(PlatformAccount).where(PlatformAccount.platform == plat_enum)
    result = await db.execute(query)
    accounts = result.scalars().all()
    for acc in accounts:
        await db.delete(acc)
    await db.commit()
    logger.info(f"Disconnected all accounts for {platform}")


# In-memory single-use OAuth state store: state -> (platform, code_verifier, expires_at).
# Fine for a single-process dev server; use Redis/DB if you run multiple workers.
_PENDING_OAUTH: dict[str, tuple[str, str, float]] = {}
_OAUTH_TTL_SECONDS = 600


def _purge_expired_oauth() -> None:
    now = time.time()
    for k in [k for k, v in _PENDING_OAUTH.items() if v[2] < now]:
        _PENDING_OAUTH.pop(k, None)


def _is_configured(value: str) -> bool:
    return bool(value) and not value.startswith("your-")


@router.get("/{platform}/auth", response_model=AuthRedirect)
async def initiate_auth(platform: str):
    """Initiate OAuth flow for a platform."""
    try:
        plat_enum = Platform(platform)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unsupported platform {platform}")

    settings = get_settings()
    _purge_expired_oauth()
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    _PENDING_OAUTH[state] = (plat_enum.value, verifier, time.time() + _OAUTH_TTL_SECONDS)

    if plat_enum == Platform.YOUTUBE:
        if not _is_configured(settings.youtube_client_id):
            raise HTTPException(
                status_code=400,
                detail="YouTube OAuth not configured. Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET in backend/.env.",
            )
        from app.publishers.youtube_publisher import YouTubePublisher

        return AuthRedirect(url=await YouTubePublisher().get_auth_url(state=state, code_verifier=verifier))

    if plat_enum == Platform.TIKTOK:
        if not _is_configured(settings.tiktok_client_key):
            raise HTTPException(
                status_code=400,
                detail="TikTok OAuth not configured. Set TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET in backend/.env.",
            )
        from app.publishers.tiktok_publisher import TikTokPublisher

        return AuthRedirect(url=await TikTokPublisher().get_auth_url(state=state, code_verifier=verifier))

    if plat_enum == Platform.TWITTER:
        if not _is_configured(settings.twitter_client_id):
            raise HTTPException(
                status_code=400,
                detail="Twitter/X OAuth not configured. Set TWITTER_CLIENT_ID and TWITTER_CLIENT_SECRET in backend/.env.",
            )
        from app.publishers.twitter_publisher import TwitterPublisher

        return AuthRedirect(url=await TwitterPublisher().get_auth_url(state=state, code_verifier=verifier))

    raise HTTPException(status_code=400, detail=f"OAuth not supported for {platform}")


@router.get("/{platform}/callback")
async def auth_callback(platform: str, code: str, state: str, db: AsyncSession = Depends(get_db)):
    """Handle OAuth callback: validate state (CSRF), exchange code, store encrypted tokens."""
    try:
        plat_enum = Platform(platform)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unsupported platform {platform}")

    # Single-use state: pop so it can't be replayed.
    _purge_expired_oauth()
    pending = _PENDING_OAUTH.pop(state, None)
    if not pending or pending[0] != plat_enum.value:
        raise HTTPException(
            status_code=400, detail="Invalid or expired OAuth state. Please restart the connection."
        )
    verifier = pending[1]

    from app.publishers import get_publisher

    publisher = get_publisher(platform)

    try:
        if plat_enum in (Platform.TWITTER, Platform.TIKTOK, Platform.YOUTUBE):
            token_info = await publisher.handle_callback(code=code, state=state, code_verifier=verifier)
        else:
            token_info = await publisher.handle_callback(code=code, state=state)
    except Exception:
        # Log full detail server-side; don't leak provider internals to the browser.
        logger.exception(f"OAuth token exchange failed for {platform}")
        raise HTTPException(status_code=400, detail=f"Failed to authenticate with {platform}. Check server logs.")

    query = select(PlatformAccount).where(PlatformAccount.platform == plat_enum)
    result = await db.execute(query)
    account = result.scalars().first()

    expires_in = float(token_info.get("expires_in", 3600))
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    if account:
        account.account_name = token_info.get("account_name", account.account_name)
        account.access_token = token_info.get("access_token", account.access_token)
        account.refresh_token = token_info.get("refresh_token") or account.refresh_token
        account.account_id = token_info.get("platform_account_id", account.account_id)
        account.token_expires_at = expires_at
        account.is_active = True
    else:
        account = PlatformAccount(
            platform=plat_enum,
            account_name=token_info.get("account_name", f"{platform}_channel"),
            access_token=token_info.get("access_token"),
            refresh_token=token_info.get("refresh_token"),
            account_id=token_info.get("platform_account_id"),
            token_expires_at=expires_at,
            is_active=True,
        )
        db.add(account)

    await db.commit()
    await db.refresh(account)
    logger.info(f"Connected live {platform} account: {account.account_name}")

    settings = get_settings()
    frontend_base = settings.frontend_url.rstrip("/")
    return RedirectResponse(url=f"{frontend_base}/settings?connected={platform}")


@router.delete("/{platform}/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def disconnect_account(platform: str, account_id: str, db: AsyncSession = Depends(get_db)):
    """Disconnect a platform account."""
    try:
        Platform(platform)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unsupported platform {platform}")

    account = await db.get(PlatformAccount, account_id)
    if not account or account.platform.value != platform:
        raise HTTPException(status_code=404, detail="Account not found for this platform")

    await db.delete(account)
    await db.commit()
    logger.info(f"Disconnected account {account_id} for {platform}")


@router.post("/{platform}/{account_id}/refresh")
async def refresh_token(platform: str, account_id: str, db: AsyncSession = Depends(get_db)):
    """Force OAuth token refresh using the platform publisher."""
    try:
        Platform(platform)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Unsupported platform {platform}")

    account = await db.get(PlatformAccount, account_id)
    if not account or account.platform.value != platform:
        raise HTTPException(status_code=404, detail="Account not found for this platform")

    if not account.oauth_connected or not account.refresh_token:
        raise HTTPException(
            status_code=400,
            detail=f"Account {account.account_name} is tag-only or has no refresh token. Authorize via OAuth first.",
        )

    from app.publishers import get_publisher

    publisher = get_publisher(platform)
    refreshed = await publisher.refresh_token(account)
    if not refreshed:
        raise HTTPException(status_code=400, detail=f"Failed to refresh OAuth token for {platform}.")

    await db.commit()
    logger.info(f"Refreshed OAuth token for account {account_id} on {platform}")
    return {"message": "Token refreshed successfully"}
