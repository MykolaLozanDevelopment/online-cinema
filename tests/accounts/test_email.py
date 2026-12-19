from unittest.mock import AsyncMock, patch

import pytest

from src.accounts.email import get_email_sender, send_activation_email


@pytest.fixture(autouse=True)
def smtp_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_USER", "user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret")
    monkeypatch.setenv("POSTGRES_DB", "cinema")
    monkeypatch.setenv("SMTP_HOST", "mailhog")
    monkeypatch.setenv("SMTP_PORT", "1025")


async def test_activation_email_contains_token_and_recipient() -> None:
    with patch("src.accounts.email.aiosmtplib.send", new=AsyncMock()) as send:
        await send_activation_email("user@example.com", "abc123")

    message = send.await_args.args[0]
    assert message["To"] == "user@example.com"
    assert "abc123" in message.get_content()


async def test_activation_email_uses_smtp_settings() -> None:
    with patch("src.accounts.email.aiosmtplib.send", new=AsyncMock()) as send:
        await send_activation_email("user@example.com", "abc123")

    assert send.await_args.kwargs == {"hostname": "mailhog", "port": 1025}


def test_get_email_sender_returns_real_sender() -> None:
    assert get_email_sender() is send_activation_email
