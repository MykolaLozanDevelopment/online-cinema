import secrets
from datetime import datetime, timedelta, timezone

ACTIVATION_TOKEN_TTL = timedelta(hours=24)
PASSWORD_RESET_TOKEN_TTL = timedelta(hours=1)


def generate_token() -> str:
    """Return a cryptographically secure URL-safe random token."""
    return secrets.token_urlsafe(32)


def get_expiration(ttl: timedelta = ACTIVATION_TOKEN_TTL) -> datetime:
    """Return a timezone-aware UTC datetime that is `ttl` from now."""
    return datetime.now(timezone.utc) + ttl


def is_expired(expires_at: datetime, now: datetime | None = None) -> bool:
    """Check whether the given timezone-aware datetime is already in the past."""
    current = now or datetime.now(timezone.utc)
    return expires_at <= current
