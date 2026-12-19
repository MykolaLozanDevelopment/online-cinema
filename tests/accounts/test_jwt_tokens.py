from datetime import datetime, timedelta, timezone

import jwt
import pytest

from src.accounts.jwt_tokens import (
    InvalidTokenError,
    _create_token,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from src.config import get_settings


def test_access_token_roundtrip() -> None:
    token = create_access_token(42)

    assert decode_token(token, "access") == 42


def test_refresh_token_roundtrip_and_expiration() -> None:
    token, expires_at = create_refresh_token(42)

    assert decode_token(token, "refresh") == 42
    remaining = expires_at - datetime.now(timezone.utc)
    assert timedelta(days=6, hours=23) < remaining <= timedelta(days=7)


def test_access_token_cannot_be_used_as_refresh() -> None:
    with pytest.raises(InvalidTokenError, match="refresh"):
        decode_token(create_access_token(1), "refresh")


def test_refresh_token_cannot_be_used_as_access() -> None:
    token, _ = create_refresh_token(1)

    with pytest.raises(InvalidTokenError, match="access"):
        decode_token(token, "access")


def test_expired_token_is_rejected() -> None:
    token, _ = _create_token(1, "access", timedelta(seconds=-1))

    with pytest.raises(InvalidTokenError):
        decode_token(token, "access")


def test_tampered_token_is_rejected() -> None:
    token = create_access_token(1)
    tampered = token[:-2] + ("AA" if not token.endswith("AA") else "BB")

    with pytest.raises(InvalidTokenError):
        decode_token(tampered, "access")


def test_token_signed_with_another_key_is_rejected() -> None:
    settings = get_settings()
    payload = {
        "sub": "1",
        "type": "access",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
    }
    forged = jwt.encode(payload, "x" * 40, algorithm=settings.JWT_ALGORITHM)

    with pytest.raises(InvalidTokenError):
        decode_token(forged, "access")


def test_garbage_is_rejected() -> None:
    with pytest.raises(InvalidTokenError):
        decode_token("not-a-jwt", "access")


def test_token_without_required_claims_is_rejected() -> None:
    settings = get_settings()
    token = jwt.encode(
        {"exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    with pytest.raises(InvalidTokenError):
        decode_token(token, "access")


def test_non_numeric_subject_is_rejected() -> None:
    settings = get_settings()
    token = jwt.encode(
        {
            "sub": "abc",
            "type": "access",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    with pytest.raises(InvalidTokenError, match="subject"):
        decode_token(token, "access")


def test_refresh_tokens_are_unique_even_when_created_at_once() -> None:
    first, _ = create_refresh_token(1)
    second, _ = create_refresh_token(1)

    assert first != second
