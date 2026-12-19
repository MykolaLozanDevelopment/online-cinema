from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy import delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.jwt_tokens import _create_token
from src.accounts.models import User
from tests.accounts.helpers import EMAIL, bearer, register_and_login

URL = "/accounts/me/"


async def test_me_returns_current_user(client: AsyncClient, sent_emails) -> None:
    tokens = await register_and_login(client, sent_emails)

    response = await client.get(URL, headers=bearer(tokens["access_token"]))

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == EMAIL
    assert body["is_active"] is True
    assert body["group"] == "USER"
    assert "hashed_password" not in body


async def test_me_without_header_returns_401(client: AsyncClient) -> None:
    response = await client.get(URL)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_me_with_garbage_token_returns_401(client: AsyncClient) -> None:
    response = await client.get(URL, headers=bearer("not-a-jwt"))

    assert response.status_code == 401


async def test_me_with_non_bearer_scheme_returns_401(client: AsyncClient) -> None:
    response = await client.get(URL, headers={"Authorization": "Basic abc"})

    assert response.status_code == 401


async def test_me_with_refresh_token_returns_401(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)

    response = await client.get(URL, headers=bearer(tokens["refresh_token"]))

    assert response.status_code == 401


async def test_me_with_expired_token_returns_401(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_and_login(client, sent_emails)
    user_id = await db_session.scalar(User.__table__.select().with_only_columns(User.id))
    expired, _ = _create_token(user_id, "access", timedelta(seconds=-1))

    response = await client.get(URL, headers=bearer(expired))

    assert response.status_code == 401


async def test_me_for_deactivated_user_returns_401(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)
    await db_session.execute(update(User).values(is_active=False))
    await db_session.commit()

    response = await client.get(URL, headers=bearer(tokens["access_token"]))

    assert response.status_code == 401


async def test_me_for_deleted_user_returns_401(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)
    await db_session.execute(delete(User))
    await db_session.commit()

    response = await client.get(URL, headers=bearer(tokens["access_token"]))

    assert response.status_code == 401
