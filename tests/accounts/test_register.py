from datetime import datetime, timedelta, timezone

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum

URL = "/accounts/register/"
PAYLOAD = {"email": "user@example.com", "password": "Str0ng!Pass"}


async def test_register_creates_inactive_user(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    response = await client.post(URL, json=PAYLOAD)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "user@example.com"
    assert body["is_active"] is False
    assert "password" not in body
    assert "hashed_password" not in body

    user = await db_session.scalar(select(User).where(User.email == "user@example.com"))
    assert user is not None
    assert user.is_active is False
    assert user.hashed_password != PAYLOAD["password"]


async def test_register_assigns_user_group(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await client.post(URL, json=PAYLOAD)

    group_name = await db_session.scalar(
        select(UserGroup.name).join(User).where(User.email == "user@example.com")
    )
    assert group_name == UserGroupEnum.USER


async def test_register_creates_activation_token_valid_for_24h(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await client.post(URL, json=PAYLOAD)

    token = await db_session.scalar(select(ActivationToken))
    assert token is not None
    remaining = token.expires_at - datetime.now(timezone.utc)
    assert timedelta(hours=23, minutes=59) < remaining <= timedelta(hours=24)


async def test_register_sends_activation_email(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await client.post(URL, json=PAYLOAD)

    token = await db_session.scalar(select(ActivationToken.token))
    assert sent_emails == [("user@example.com", token)]


async def test_register_duplicate_email_returns_409(
    client: AsyncClient, sent_emails
) -> None:
    await client.post(URL, json=PAYLOAD)

    response = await client.post(URL, json=PAYLOAD)

    assert response.status_code == 409
    assert len(sent_emails) == 1


async def test_register_email_is_case_insensitive(
    client: AsyncClient, sent_emails
) -> None:
    await client.post(URL, json=PAYLOAD)

    response = await client.post(
        URL, json={"email": "USER@Example.com", "password": "Str0ng!Pass"}
    )

    assert response.status_code == 409


async def test_register_weak_password_returns_422(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    response = await client.post(
        URL, json={"email": "user@example.com", "password": "weak"}
    )

    assert response.status_code == 422
    assert await db_session.scalar(select(func.count()).select_from(User)) == 0
    assert sent_emails == []


async def test_register_invalid_email_returns_422(
    client: AsyncClient, sent_emails
) -> None:
    response = await client.post(
        URL, json={"email": "not-an-email", "password": "Str0ng!Pass"}
    )

    assert response.status_code == 422
