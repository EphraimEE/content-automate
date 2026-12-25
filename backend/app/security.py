"""Security utilities: Fernet token encryption at rest and API access control."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from functools import lru_cache
from typing import Any

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request, status
from sqlalchemy import Text
from sqlalchemy.types import TypeDecorator

from app.config import get_settings

logger = logging.getLogger(__name__)

_INSECURE_PLACEHOLDERS = {
    "",
    "change-me-in-production",
    "change-this-to-a-random-secret-key",
}


@lru_cache
def get_fernet() -> Fernet:
    """Derive a deterministic 32-byte URL-safe base64 Fernet key from APP_SECRET_KEY."""
    settings = get_settings()
    secret = settings.app_secret_key or ""
    if secret in _INSECURE_PLACEHOLDERS:
        logger.warning(
            "APP_SECRET_KEY is using a placeholder value! Set a strong random secret in backend/.env."
        )
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    fernet_key = base64.urlsafe_b64encode(digest)
    return Fernet(fernet_key)


def encrypt_value(plaintext: str | None) -> str | None:
    """Encrypt a plaintext string with Fernet. Idempotent if already encrypted."""
    if plaintext is None or plaintext == "":
        return plaintext
    f = get_fernet()
    # Avoid double-encrypting if already a valid Fernet token under our key
    if plaintext.startswith("gAAAA"):
        try:
            f.decrypt(plaintext.encode("utf-8"))
            return plaintext
        except InvalidToken:
            pass
    return f.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_value(ciphertext: str | None) -> str | None:
    """Decrypt a Fernet token string. Gracefully returns legacy plaintext if unencrypted."""
    if ciphertext is None or ciphertext == "":
        return ciphertext
    f = get_fernet()
    try:
        return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        # Legacy plaintext value stored prior to encryption migration
        return ciphertext


class EncryptedText(TypeDecorator):
    """SQLAlchemy column type that transparently encrypts/decrypts values at rest using Fernet."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: Any, dialect: Any) -> str | None:
        if value is None:
            return None
        return encrypt_value(str(value))

    def process_result_value(self, value: Any, dialect: Any) -> str | None:
        if value is None:
            return None
        return decrypt_value(str(value))


_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}


async def verify_request_security(request: Request) -> None:
    """Verify API authentication or enforce localhost-only access when API_KEY is unset."""
    settings = get_settings()
    path = request.url.path

    # Allow health check and OAuth provider redirect callbacks
    if path == "/api/health" or (path.startswith("/api/platforms/") and path.endswith("/callback")):
        return

    # Extract provided API key from X-API-Key or Authorization: Bearer
    provided_key = request.headers.get("X-API-Key") or ""
    if not provided_key:
        auth_header = request.headers.get("Authorization") or ""
        if auth_header.lower().startswith("bearer "):
            provided_key = auth_header[7:].strip()

    configured_key = (settings.api_key or "").strip()

    if configured_key:
        if not provided_key or not hmac.compare_digest(provided_key, configured_key):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing API key.",
            )
        return

    # When no API_KEY is configured, strictly require loopback client address
    client_host = request.client.host if request.client else ""
    if client_host not in _LOOPBACK_HOSTS:
        logger.warning(f"Rejected non-local request from {client_host} to {path} (API_KEY not configured)")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Remote access denied. Bind to 127.0.0.1 or configure API_KEY for non-local access.",
        )
