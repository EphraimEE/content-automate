from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, Optional

import google.oauth2.credentials
import google_auth_oauthlib.flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from app.config import get_settings
from app.formatter.base import FormattedContent
from app.models import PlatformAccount

from .base import BasePublisher, PublishResult

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"]
API_SERVICE_NAME = "youtube"
API_VERSION = "v3"

class YouTubePublisher(BasePublisher):
    """YouTube publisher using Google API Client."""

    def _get_client_config(self) -> Dict[str, Any]:
        settings = get_settings()
        return {
            "web": {
                "client_id": settings.youtube_client_id,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
                "client_secret": settings.youtube_client_secret,
                "redirect_uris": [settings.youtube_redirect_uri]
            }
        }

    async def get_auth_url(self, state: str, code_verifier: str = "") -> str:
        """Get the Google OAuth consent URL (PKCE-enabled)."""
        flow = google_auth_oauthlib.flow.Flow.from_client_config(
            self._get_client_config(),
            scopes=SCOPES
        )
        flow.redirect_uri = get_settings().youtube_redirect_uri
        kwargs: Dict[str, Any] = {}
        if code_verifier:
            kwargs["code_verifier"] = code_verifier
            kwargs["autogenerate_code_verifier"] = False
            import base64, hashlib
            kwargs["code_challenge"] = base64.urlsafe_b64encode(
                hashlib.sha256(code_verifier.encode("utf-8")).digest()
            ).decode("utf-8").rstrip("=")
            kwargs["code_challenge_method"] = "S256"
        authorization_url, _ = flow.authorization_url(
            access_type='offline',
            include_granted_scopes='true',
            state=state,
            prompt='consent',
            **{k: v for k, v in kwargs.items() if k in ("code_challenge", "code_challenge_method")}
        )
        return authorization_url

    async def handle_callback(self, code: str, state: str, code_verifier: str = "") -> Dict[str, Any]:
        """Exchange code for Google tokens."""
        flow = google_auth_oauthlib.flow.Flow.from_client_config(
            self._get_client_config(),
            scopes=SCOPES,
            state=state
        )
        flow.redirect_uri = get_settings().youtube_redirect_uri
        
        if code_verifier:
            flow.fetch_token(code=code, code_verifier=code_verifier)
        else:
            flow.fetch_token(code=code)
        
        credentials = flow.credentials
        
        # Get channel info
        youtube = build(API_SERVICE_NAME, API_VERSION, credentials=credentials)
        channels_response = youtube.channels().list(mine=True, part="snippet").execute()
        
        account_name = "Unknown Channel"
        account_id = "unknown"
        if channels_response.get("items"):
            channel = channels_response["items"][0]
            account_name = channel["snippet"]["title"]
            account_id = channel["id"]
        
        return {
            "access_token": credentials.token,
            "refresh_token": credentials.refresh_token,
            "expires_in": max(
                (credentials.expiry - datetime.utcnow()).total_seconds(), 60
            ) if credentials.expiry else 3600,
            "platform_account_id": account_id,
            "account_name": account_name
        }

    async def refresh_token(self, account: PlatformAccount) -> bool:
        """Refresh Google OAuth token."""
        settings = get_settings()
        credentials = google.oauth2.credentials.Credentials(
            token=account.access_token,
            refresh_token=account.refresh_token,
            client_id=settings.youtube_client_id,
            client_secret=settings.youtube_client_secret,
            token_uri="https://oauth2.googleapis.com/token"
        )
        
        import google.auth.transport.requests
        request = google.auth.transport.requests.Request()
        
        try:
            credentials.refresh(request)
            account.access_token = credentials.token
            # refresh_token typically doesn't change, but it could
            if credentials.refresh_token:
                account.refresh_token = credentials.refresh_token
            return True
        except Exception as e:
            logger.error(f"Failed to refresh YouTube token: {e}")
            return False

    def _get_youtube_client(self, account: PlatformAccount) -> Any:
        settings = get_settings()
        credentials = google.oauth2.credentials.Credentials(
            token=account.access_token,
            refresh_token=account.refresh_token,
            client_id=settings.youtube_client_id,
            client_secret=settings.youtube_client_secret,
            token_uri="https://oauth2.googleapis.com/token"
        )
        return build(API_SERVICE_NAME, API_VERSION, credentials=credentials)

    async def publish(self, content: FormattedContent, account: PlatformAccount) -> PublishResult:
        """Publish video to YouTube."""
        logger.info(f"Publishing to YouTube for account {account.account_name}")
        
        try:
            youtube = self._get_youtube_client(account)
            
            body = {
                "snippet": {
                    "title": content.title,
                    "description": content.description,
                    "tags": content.tags,
                    "categoryId": content.extra_metadata.get("categoryId", "22")
                },
                "status": {
                    "privacyStatus": content.extra_metadata.get("privacyStatus", "private")
                }
            }
            
            # Resumable upload
            media = MediaFileUpload(
                str(content.video_path), 
                mimetype='video/*',
                chunksize=-1,
                resumable=True
            )
            
            request = youtube.videos().insert(
                part=",".join(body.keys()),
                body=body,
                media_body=media
            )
            
            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    logger.info(f"Uploaded {int(status.progress() * 100)}%")
                    
            video_id = response.get("id")
            if video_id:
                return PublishResult(
                    success=True,
                    platform_post_id=video_id,
                    url=f"https://www.youtube.com/watch?v={video_id}"
                )
            else:
                return PublishResult(
                    success=False,
                    error_message="Upload finished but no video ID returned."
                )
                
        except HttpError as e:
            logger.error(f"YouTube HTTP Error: {e.resp.status} - {e.content}")
            return PublishResult(success=False, error_message=f"API Error: {e.resp.status}")
        except Exception as e:
            logger.error(f"Failed to publish to YouTube: {e}")
            return PublishResult(success=False, error_message=str(e))

    async def get_post_status(self, post_id: str, account: PlatformAccount) -> Dict[str, Any]:
        """Check status of a YouTube video."""
        try:
            youtube = self._get_youtube_client(account)
            response = youtube.videos().list(
                part="status,snippet",
                id=post_id
            ).execute()
            
            if not response.get("items"):
                return {"status": "not_found"}
                
            video = response["items"][0]
            return {
                "status": video["status"]["uploadStatus"],
                "privacy": video["status"]["privacyStatus"],
                "title": video["snippet"]["title"]
            }
        except Exception as e:
            logger.error(f"Failed to get YouTube post status: {e}")
            return {"status": "error", "message": str(e)}
