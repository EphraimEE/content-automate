from __future__ import annotations

import logging
import urllib.parse
from typing import Any, Dict

import httpx
from app.config import get_settings
from app.formatter.base import FormattedContent
from app.models import PlatformAccount

from .base import BasePublisher, PublishResult

logger = logging.getLogger(__name__)

class TikTokPublisher(BasePublisher):
    """TikTok Publisher using Content Posting API."""

    def __init__(self):
        self.base_url = "https://open.tiktokapis.com"

    async def get_auth_url(self, state: str, code_verifier: str = "") -> str:
        """Get TikTok OAuth URL with PKCE."""
        import hashlib
        import base64
        
        settings = get_settings()
        
        # Create S256 code challenge
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode("utf-8")).digest()
        ).decode("utf-8").rstrip("=")
        
        params = {
            "client_key": settings.tiktok_client_key,
            "response_type": "code",
            "scope": "video.upload",
            "redirect_uri": settings.tiktok_redirect_uri,
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256"
        }
        query_string = urllib.parse.urlencode(params)
        return f"https://www.tiktok.com/v2/auth/authorize/?{query_string}"

    async def handle_callback(self, code: str, state: str, code_verifier: str = "") -> Dict[str, Any]:
        """Exchange code for TikTok tokens using PKCE verifier."""
        settings = get_settings()
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v2/oauth/token/",
                data={
                    "client_key": settings.tiktok_client_key,
                    "client_secret": settings.tiktok_client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": settings.tiktok_redirect_uri,
                    "code_verifier": code_verifier
                }
            )
            
            data = response.json()
            if "data" not in data or "access_token" not in data["data"]:
                logger.error(f"TikTok token error: {data}")
                raise ValueError("Failed to get TikTok token")
                
            token_data = data["data"]
            
            # Get user info
            user_res = await client.get(
                f"{self.base_url}/v2/user/info/",
                headers={"Authorization": f"Bearer {token_data['access_token']}"},
                params={"fields": "open_id,display_name"}
            )
            user_data = user_res.json()
            
            account_name = "TikTok User"
            account_id = token_data.get("open_id", "")
            if "data" in user_data and "user" in user_data["data"]:
                account_name = user_data["data"]["user"].get("display_name", account_name)
            
            return {
                "access_token": token_data["access_token"],
                "refresh_token": token_data["refresh_token"],
                "expires_in": token_data.get("expires_in", 86400),
                "platform_account_id": account_id,
                "account_name": account_name
            }

    async def refresh_token(self, account: PlatformAccount) -> bool:
        """Refresh TikTok token."""
        settings = get_settings()
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/v2/oauth/token/",
                data={
                    "client_key": settings.tiktok_client_key,
                    "client_secret": settings.tiktok_client_secret,
                    "refresh_token": account.refresh_token,
                    "grant_type": "refresh_token"
                }
            )
            
            data = response.json()
            if "data" in data and "access_token" in data["data"]:
                account.access_token = data["data"]["access_token"]
                account.refresh_token = data["data"]["refresh_token"]
                return True
                
            logger.error(f"Failed to refresh TikTok token: {data}")
            return False

    async def publish(self, content: FormattedContent, account: PlatformAccount) -> PublishResult:
        """Publish video to TikTok using direct post."""
        logger.info(f"Publishing to TikTok for account {account.account_name}")
        
        async with httpx.AsyncClient() as client:
            # 1. Initialize upload
            init_payload = {
                "post_info": {
                    "title": content.description, # TikTok caption
                    "privacy_level": content.extra_metadata.get("privacy_level", "PRIVATE_TO_ME"),
                    "disable_comment": content.extra_metadata.get("disable_comment", False),
                    "disable_duet": content.extra_metadata.get("disable_duet", False),
                    "disable_stitch": content.extra_metadata.get("disable_stitch", False)
                },
                "source_info": {
                    "source": "FILE_UPLOAD",
                    "video_size": content.video_path.stat().st_size,
                    "chunk_size": content.video_path.stat().st_size,
                    "total_chunk_count": 1
                }
            }
            
            init_res = await client.post(
                f"{self.base_url}/v2/post/publish/video/init/",
                headers={"Authorization": f"Bearer {account.access_token}"},
                json=init_payload
            )
            
            init_data = init_res.json()
            if "data" not in init_data or "publish_id" not in init_data["data"]:
                return PublishResult(success=False, error_message=f"Init failed: {init_data}")
                
            publish_id = init_data["data"]["publish_id"]
            upload_url = init_data["data"]["upload_url"]
            
            # 2. Upload file
            with open(content.video_path, "rb") as f:
                video_bytes = f.read()
                
            upload_res = await client.put(
                upload_url,
                headers={"Content-Type": "video/mp4", "Content-Range": f"bytes 0-{len(video_bytes)-1}/{len(video_bytes)}"},
                content=video_bytes,
                timeout=60.0
            )
            
            if upload_res.status_code not in (200, 201):
                return PublishResult(success=False, error_message=f"Upload failed: {upload_res.text}")
                
            # TikTok processes asynchronously, return the publish_id
            return PublishResult(
                success=True,
                platform_post_id=publish_id,
                url=None # Direct URL not immediately available
            )

    async def get_post_status(self, post_id: str, account: PlatformAccount) -> Dict[str, Any]:
        """Check status of TikTok publish task."""
        async with httpx.AsyncClient() as client:
            res = await client.post(
                f"{self.base_url}/v2/post/publish/status/fetch/",
                headers={"Authorization": f"Bearer {account.access_token}"},
                json={"publish_id": post_id}
            )
            
            data = res.json()
            if "data" in data and "status" in data["data"]:
                return {
                    "status": data["data"]["status"],
                    "public_url": data["data"].get("public_url")
                }
            
            return {"status": "unknown", "raw": data}
