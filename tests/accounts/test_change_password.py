from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import RefreshToken
from tests.accounts.helpers import EMAIL, PASSWORD, bearer, register_and_login

URL = "/accounts/change-password/"
LOGIN_URL = "/accounts/login/"
REFRESH_URL = "/accounts/refresh/"
NEW_PASSWORD = "N3w!Passw0rd"


async def try_login(client: AsyncClient, password: str):
    return await client.post(LOGIN_URL, json={"email": EMAIL, "password": password})


async def test_change_password_success(client: AsyncClient, sent_emails) -> None:
    tokens = await register_and_login(client, sent_emails)

    response = await client.post(
        URL,
        json={"old_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=bearer(tokens["access_token"]),
    )

    assert response.status_code == 200
    assert (await try_login(client, NEW_PASSWORD)).status_code == 200
    assert (await try_login(client, PASSWORD)).status_code == 401


async def test_wrong_old_password_returns_400_and_keeps_password(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)

    response = await client.post(
        URL,
        json={"old_password": "Wr0ng!Pass", "new_password": NEW_PASSWORD},
        headers=bearer(tokens["access_token"]),
    )

    assert response.status_code == 400
    assert (await try_login(client, PASSWORD)).status_code == 200


async def test_new_password_equal_to_old_returns_400(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)

    response = await client.post(
        URL,
        json={"old_password": PASSWORD, "new_password": PASSWORD},
        headers=bearer(tokens["access_token"]),
    )

    assert response.status_code == 400


async def test_weak_new_password_returns_422(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)

    response = await client.post(
        URL,
        json={"old_password": PASSWORD, "new_password": "weak"},
        headers=bearer(tokens["access_token"]),
    )

    assert response.status_code == 422
    assert (await try_login(client, PASSWORD)).status_code == 200


async def test_change_password_without_auth_returns_401(
    client: AsyncClient,
) -> None:
    response = await client.post(
        URL, json={"old_password": PASSWORD, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 401


async def test_change_password_revokes_refresh_tokens(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)

    await client.post(
        URL,
        json={"old_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=bearer(tokens["access_token"]),
    )

    count = await db_session.scalar(select(func.count()).select_from(RefreshToken))
    assert count == 0
    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 401
