import pytest
from httpx import AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.email import get_email_sender
from src.accounts.models import User, UserGroup
from src.database import get_db
from src.main import app

REGISTER_URL = "/accounts/register/"
RESEND_URL = "/accounts/resend-activation/"
PAYLOAD = {"email": "user@example.com", "password": "Str0ng!Pass"}


async def broken_sender(email: str, token: str) -> None:
    raise RuntimeError("SMTP is down")


class RaceSession:
    """Session wrapper whose first `scalar` call (the duplicate check) finds nothing.

    Simulates two concurrent registrations with the same email: the pre-check
    passes, and the unique constraint fails on flush.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._first_scalar = True

    async def scalar(self, statement):
        if self._first_scalar:
            self._first_scalar = False
            return None
        return await self._session.scalar(statement)

    def __getattr__(self, name: str):
        return getattr(self._session, name)


@pytest.fixture
def failing_email_sender():
    app.dependency_overrides[get_email_sender] = lambda: broken_sender
    yield
    app.dependency_overrides.pop(get_email_sender, None)


async def test_register_returns_500_when_default_group_is_missing(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await db_session.execute(delete(UserGroup))
    await db_session.commit()

    response = await client.post(REGISTER_URL, json=PAYLOAD)

    assert response.status_code == 500
    assert await db_session.scalar(select(func.count()).select_from(User)) == 0


async def test_register_returns_409_on_concurrent_duplicate(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await client.post(REGISTER_URL, json=PAYLOAD)
    app.dependency_overrides[get_db] = lambda: RaceSession(db_session)

    response = await client.post(REGISTER_URL, json=PAYLOAD)

    assert response.status_code == 409
    assert len(sent_emails) == 1


async def test_register_succeeds_even_if_email_sending_fails(
    client: AsyncClient, db_session: AsyncSession, failing_email_sender
) -> None:
    response = await client.post(REGISTER_URL, json=PAYLOAD)

    assert response.status_code == 201
    assert await db_session.scalar(select(func.count()).select_from(User)) == 1


async def test_resend_succeeds_even_if_email_sending_fails(
    client: AsyncClient, sent_emails
) -> None:
    await client.post(REGISTER_URL, json=PAYLOAD)
    app.dependency_overrides[get_email_sender] = lambda: broken_sender

    response = await client.post(RESEND_URL, json={"email": PAYLOAD["email"]})

    assert response.status_code == 200
