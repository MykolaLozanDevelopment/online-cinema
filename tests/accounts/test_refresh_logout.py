from datetime import datetime, timedelta, timezone

from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.jwt_tokens import decode_token
from src.accounts.models import RefreshToken, User

REGISTER_URL = "/accounts/register/"
ACTIVATE_URL = "/accounts/activate/"
LOGIN_URL = "/accounts/login/"
REFRESH_URL = "/accounts/refresh/"
LOGOUT_URL = "/accounts/logout/"
EMAIL = "user@example.com"
PASSWORD = "Str0ng!Pass"


async def login(client: AsyncClient, sent_emails) -> dict:
    """Register, activate and log in the test user; return the token pair."""
    await client.post(REGISTER_URL, json={"email": EMAIL, "password": PASSWORD})
    await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": sent_emails[-1][1]})
    response = await client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    return response.json()


async def count_refresh_tokens(db: AsyncSession) -> int:
    return await db.scalar(select(func.count()).select_from(RefreshToken))


# ---- refresh ----


async def test_refresh_returns_new_access_token(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await login(client, sent_emails)
    user_id = await db_session.scalar(select(User.id).where(User.email == EMAIL))

    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert decode_token(body["access_token"], "access") == user_id


async def test_refresh_token_can_be_used_several_times(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await login(client, sent_emails)

    for _ in range(2):
        response = await client.post(
            REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
        )
        assert response.status_code == 200


async def test_refresh_with_access_token_returns_401(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await login(client, sent_emails)

    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["access_token"]}
    )

    assert response.status_code == 401


async def test_refresh_with_garbage_returns_401(client: AsyncClient) -> None:
    response = await client.post(REFRESH_URL, json={"refresh_token": "not-a-jwt"})

    assert response.status_code == 401


async def test_refresh_with_token_missing_in_database_returns_401(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await login(client, sent_emails)
    await db_session.execute(RefreshToken.__table__.delete())
    await db_session.commit()

    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 401


async def test_refresh_with_expired_database_record_returns_401(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await login(client, sent_emails)
    await db_session.execute(
        update(RefreshToken).values(
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)
        )
    )
    await db_session.commit()

    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 401


async def test_refresh_for_deactivated_user_returns_401(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await login(client, sent_emails)
    await db_session.execute(update(User).values(is_active=False))
    await db_session.commit()

    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 401


# ---- logout ----


async def test_logout_deletes_refresh_token(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    tokens = await login(client, sent_emails)

    response = await client.post(
        LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 200
    assert await count_refresh_tokens(db_session) == 0


async def test_refresh_does_not_work_after_logout(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await login(client, sent_emails)
    await client.post(LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]})

    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 401


async def test_logout_keeps_other_sessions(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    first = await login(client, sent_emails)
    second = (
        await client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    ).json()

    await client.post(LOGOUT_URL, json={"refresh_token": first["refresh_token"]})

    assert await count_refresh_tokens(db_session) == 1
    response = await client.post(
        REFRESH_URL, json={"refresh_token": second["refresh_token"]}
    )
    assert response.status_code == 200


async def test_repeated_logout_with_same_token_is_safe(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await login(client, sent_emails)
    await client.post(LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]})

    response = await client.post(
        LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]}
    )

    assert response.status_code == 200


async def test_logout_with_invalid_token_returns_401(client: AsyncClient) -> None:
    response = await client.post(LOGOUT_URL, json={"refresh_token": "not-a-jwt"})

    assert response.status_code == 401


async def test_logout_with_access_token_returns_401(
    client: AsyncClient, sent_emails
) -> None:
    tokens = await login(client, sent_emails)

    response = await client.post(
        LOGOUT_URL, json={"refresh_token": tokens["access_token"]}
    )

    assert response.status_code == 401
