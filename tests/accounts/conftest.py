import pytest

from src.accounts.email import get_email_sender, get_password_reset_sender
from src.main import app


@pytest.fixture
def sent_emails() -> list[tuple[str, str]]:
    """Replaces the activation email sender; collects (email, token) pairs."""
    outbox: list[tuple[str, str]] = []

    async def fake_sender(email: str, token: str) -> None:
        outbox.append((email, token))

    app.dependency_overrides[get_email_sender] = lambda: fake_sender
    yield outbox
    app.dependency_overrides.pop(get_email_sender, None)


@pytest.fixture
def sent_reset_emails() -> list[tuple[str, str]]:
    """Replaces the password reset email sender; collects (email, token) pairs."""
    outbox: list[tuple[str, str]] = []

    async def fake_sender(email: str, token: str) -> None:
        outbox.append((email, token))

    app.dependency_overrides[get_password_reset_sender] = lambda: fake_sender
    yield outbox
    app.dependency_overrides.pop(get_password_reset_sender, None)
