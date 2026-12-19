from datetime import datetime, timedelta, timezone

from src.accounts.tokens import (
    ACTIVATION_TOKEN_TTL,
    generate_token,
    get_expiration,
    is_expired,
)


def test_generated_tokens_are_unique() -> None:
    assert generate_token() != generate_token()


def test_generated_token_is_long_enough() -> None:
    assert len(generate_token()) >= 32


def test_default_expiration_is_24_hours_from_now() -> None:
    before = datetime.now(timezone.utc)
    expires_at = get_expiration()
    after = datetime.now(timezone.utc)

    assert before + ACTIVATION_TOKEN_TTL <= expires_at <= after + ACTIVATION_TOKEN_TTL


def test_custom_ttl_is_respected() -> None:
    expires_at = get_expiration(timedelta(minutes=10))

    assert expires_at < datetime.now(timezone.utc) + timedelta(minutes=11)


def test_token_in_the_future_is_not_expired() -> None:
    assert is_expired(datetime.now(timezone.utc) + timedelta(hours=1)) is False


def test_token_in_the_past_is_expired() -> None:
    assert is_expired(datetime.now(timezone.utc) - timedelta(seconds=1)) is True


def test_expiration_check_accepts_custom_now() -> None:
    expires_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    assert is_expired(expires_at, now=datetime(2026, 1, 2, tzinfo=timezone.utc)) is True
    assert is_expired(expires_at, now=datetime(2025, 12, 31, tzinfo=timezone.utc)) is False
