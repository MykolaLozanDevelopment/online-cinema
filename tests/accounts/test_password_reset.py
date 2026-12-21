from datetime import datetime, timedelta, timezone

from httpx import AsyncClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.email import get_password_reset_sender
from src.accounts.models import PasswordResetToken, RefreshToken, User
from src.main import app
from tests.accounts.helpers import EMAIL, PASSWORD, register_and_login

FORGOT_URL = "/accounts/forgot-password/"
RESET_URL = "/accounts/reset-password/"
LOGIN_URL = "/accounts/login/"
REFRESH_URL = "/accounts/refresh/"
NEW_PASSWORD = "N3w!Passw0rd"


async def request_reset(client: AsyncClient, sent_reset_emails) -> str:
    await client.post(FORGOT_URL, json={"email": EMAIL})
    return sent_reset_emails[-1][1]


async def reset(client: AsyncClient, token: str, password: str = NEW_PASSWORD):
    return await client.post(
        RESET_URL, json={"email": EMAIL, "token": token, "new_password": password}
    )


async def try_login(client: AsyncClient, password: str):
    return await client.post(LOGIN_URL, json={"email": EMAIL, "password": password})


async def count_reset_tokens(db: AsyncSession) -> int:
    return await db.scalar(select(func.count()).select_from(PasswordResetToken))


# ---- forgot-password ----


async def test_forgot_password_sends_email_and_stores_token(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)

    response = await client.post(FORGOT_URL, json={"email": EMAIL})

    assert response.status_code == 200
    stored = await db_session.scalar(select(PasswordResetToken.token))
    assert sent_reset_emails == [(EMAIL, stored)]


async def test_reset_token_is_valid_for_one_hour(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)

    await client.post(FORGOT_URL, json={"email": EMAIL})

    expires_at = await db_session.scalar(select(PasswordResetToken.expires_at))
    remaining = expires_at - datetime.now(timezone.utc)
    assert timedelta(minutes=59) < remaining <= timedelta(hours=1)


async def test_forgot_password_unknown_email_gives_same_response(
    client: AsyncClient, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    known = await client.post(FORGOT_URL, json={"email": EMAIL})

    unknown = await client.post(FORGOT_URL, json={"email": "nobody@example.com"})

    assert unknown.status_code == 200
    assert unknown.json() == known.json()
    assert len(sent_reset_emails) == 1


async def test_forgot_password_for_inactive_user_sends_nothing(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await client.post(
        "/accounts/register/", json={"email": EMAIL, "password": PASSWORD}
    )

    response = await client.post(FORGOT_URL, json={"email": EMAIL})

    assert response.status_code == 200
    assert sent_reset_emails == []
    assert await count_reset_tokens(db_session) == 0


async def test_second_request_replaces_previous_token(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    first = await request_reset(client, sent_reset_emails)
    second = await request_reset(client, sent_reset_emails)

    assert first != second
    assert await count_reset_tokens(db_session) == 1
    assert (await reset(client, first)).status_code == 400
    assert (await reset(client, second)).status_code == 200


async def test_forgot_password_succeeds_even_if_email_sending_fails(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_and_login(client, sent_emails)

    async def broken_sender(email: str, token: str) -> None:
        raise RuntimeError("SMTP is down")

    app.dependency_overrides[get_password_reset_sender] = lambda: broken_sender
    try:
        response = await client.post(FORGOT_URL, json={"email": EMAIL})
    finally:
        app.dependency_overrides.pop(get_password_reset_sender, None)

    assert response.status_code == 200
    assert await count_reset_tokens(db_session) == 1


# ---- reset-password ----


async def test_reset_password_with_valid_token(
    client: AsyncClient, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    token = await request_reset(client, sent_reset_emails)

    response = await reset(client, token)

    assert response.status_code == 200
    assert (await try_login(client, NEW_PASSWORD)).status_code == 200
    assert (await try_login(client, PASSWORD)).status_code == 401


async def test_reset_token_is_single_use(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    token = await request_reset(client, sent_reset_emails)
    await reset(client, token)

    response = await reset(client, token, password="An0ther!Passw0rd")

    assert response.status_code == 400
    assert await count_reset_tokens(db_session) == 0
    assert (await try_login(client, NEW_PASSWORD)).status_code == 200


async def test_reset_with_wrong_token_returns_400(
    client: AsyncClient, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    await request_reset(client, sent_reset_emails)

    response = await reset(client, "wrong")

    assert response.status_code == 400
    assert (await try_login(client, PASSWORD)).status_code == 200


async def test_reset_with_non_ascii_token_returns_400(
    client: AsyncClient, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    await request_reset(client, sent_reset_emails)

    response = await reset(client, "токен")

    assert response.status_code == 400


async def test_reset_with_expired_token_returns_400(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    token = await request_reset(client, sent_reset_emails)
    await db_session.execute(
        update(PasswordResetToken).values(
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)
        )
    )
    await db_session.commit()

    response = await reset(client, token)

    assert response.status_code == 400
    assert (await try_login(client, PASSWORD)).status_code == 200


async def test_reset_for_unknown_email_returns_400(client: AsyncClient) -> None:
    response = await client.post(
        RESET_URL,
        json={
            "email": "nobody@example.com",
            "token": "whatever",
            "new_password": NEW_PASSWORD,
        },
    )

    assert response.status_code == 400


async def test_reset_without_requested_token_returns_400(
    client: AsyncClient, sent_emails
) -> None:
    await register_and_login(client, sent_emails)

    response = await reset(client, "whatever")

    assert response.status_code == 400


async def test_reset_for_deactivated_user_returns_400(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    token = await request_reset(client, sent_reset_emails)
    await db_session.execute(update(User).values(is_active=False))
    await db_session.commit()

    response = await reset(client, token)

    assert response.status_code == 400


async def test_reset_with_weak_password_returns_422_and_keeps_token(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    await register_and_login(client, sent_emails)
    token = await request_reset(client, sent_reset_emails)

    response = await reset(client, token, password="weak")

    assert response.status_code == 422
    assert await count_reset_tokens(db_session) == 1
    assert (await reset(client, token)).status_code == 200


async def test_reset_revokes_refresh_tokens(
    client: AsyncClient, db_session: AsyncSession, sent_emails, sent_reset_emails
) -> None:
    tokens = await register_and_login(client, sent_emails)
    token = await request_reset(client, sent_reset_emails)

    await reset(client, token)

    count = await db_session.scalar(select(func.count()).select_from(RefreshToken))
    assert count == 0
    response = await client.post(
        REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}
    )
    assert response.status_code == 401
