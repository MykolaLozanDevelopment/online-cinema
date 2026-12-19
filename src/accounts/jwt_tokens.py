import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

import jwt

from src.config import get_settings

TokenType = Literal["access", "refresh"]


class InvalidTokenError(Exception):
    """Raised when a JWT is malformed, expired, tampered with or of a wrong type."""


def _create_token(
    user_id: int, token_type: TokenType, ttl: timedelta
) -> tuple[str, datetime]:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + ttl
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": expires_at,
    }
    token = jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, expires_at


def create_access_token(user_id: int) -> str:
    """Create a short-lived access token for the given user."""
    ttl = timedelta(minutes=get_settings().ACCESS_TOKEN_TTL_MINUTES)
    token, _ = _create_token(user_id, "access", ttl)
    return token


def create_refresh_token(user_id: int) -> tuple[str, datetime]:
    """Create a refresh token. Returns the token and its expiration time."""
    ttl = timedelta(days=get_settings().REFRESH_TOKEN_TTL_DAYS)
    return _create_token(user_id, "refresh", ttl)


def decode_token(token: str, expected_type: TokenType) -> int:
    """Validate a JWT and return the user id stored in it.

    Raises:
        InvalidTokenError: if the token is invalid, expired or has a wrong type.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["exp", "sub", "type"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Invalid or expired token.") from exc

    if payload["type"] != expected_type:
        raise InvalidTokenError(f"Expected a {expected_type} token.")

    try:
        return int(payload["sub"])
    except ValueError as exc:
        raise InvalidTokenError("Invalid token subject.") from exc
