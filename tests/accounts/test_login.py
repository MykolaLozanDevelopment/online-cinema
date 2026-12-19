from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.jwt_tokens import decode_token
from src.accounts.models import RefreshToken, User

REGISTER_URL = "/accounts/register/"
ACTIVATE_URL = "/accounts/activate/"
LOGIN_URL = "/accounts/login/"
EMAIL = "user@example.com"
PASSWORD = "Str0ng!Pass"


async def create_user(client: AsyncClient, sent_emails, activate: bool = True) -> None:
    await client.post(REGISTER_URL, json={"email": EMAIL, "password": PASSWORD})
    if activate:
        token = sent_emails[-1][1]
        await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": token})


async def test_login_returns_token_pair(client: AsyncClient, sent_emails) -> None:
    await create_user(client, sent_emails)

    response = await client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]


async def test_tokens_belong_to_the_user(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await create_user(client, sent_emails)
    user_id = await db_session.scalar(select(User.id).where(User.email == EMAIL))

    body = (
        await client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    ).json()

    assert decode_token(body["access_token"], "access") == user_id
    assert decode_token(body["refresh_token"], "refresh") == user_id


async def test_refresh_token_is_stored_in_database(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await create_user(client, sent_emails)

    body = (
        await client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    ).json()

    stored = await db_session.scalar(select(RefreshToken.token))
    assert stored == body["refresh_token"]


async def test_each_login_creates_a_new_refresh_token(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await create_user(client, sent_emails)

    for _ in range(2):
        await client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})

    count = await db_session.scalar(select(func.count()).select_from(RefreshToken))
    assert count == 2


async def test_login_email_is_case_insensitive(
    client: AsyncClient, sent_emails
) -> None:
    await create_user(client, sent_emails)

    response = await client.post(
        LOGIN_URL, json={"email": "USER@Example.com", "password": PASSWORD}
    )

    assert response.status_code == 200


async def test_wrong_password_returns_401(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await create_user(client, sent_emails)

    response = await client.post(
        LOGIN_URL, json={"email": EMAIL, "password": "Wr0ng!Pass"}
    )

    assert response.status_code == 401
    count = await db_session.scalar(select(func.count()).select_from(RefreshToken))
    assert count == 0


async def test_unknown_email_gives_same_response_as_wrong_password(
    client: AsyncClient, sent_emails
) -> None:
    await create_user(client, sent_emails)
    wrong_password = await client.post(
        LOGIN_URL, json={"email": EMAIL, "password": "Wr0ng!Pass"}
    )

    unknown_email = await client.post(
        LOGIN_URL, json={"email": "nobody@example.com", "password": PASSWORD}
    )

    assert unknown_email.status_code == 401
    assert unknown_email.json() == wrong_password.json()


async def test_inactive_user_with_correct_password_returns_403(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await create_user(client, sent_emails, activate=False)

    response = await client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})

    assert response.status_code == 403
    count = await db_session.scalar(select(func.count()).select_from(RefreshToken))
    assert count == 0


async def test_inactive_user_with_wrong_password_returns_401(
    client: AsyncClient, sent_emails
) -> None:
    await create_user(client, sent_emails, activate=False)

    response = await client.post(
        LOGIN_URL, json={"email": EMAIL, "password": "Wr0ng!Pass"}
    )

    assert response.status_code == 401


async def test_login_with_invalid_email_format_returns_422(
    client: AsyncClient,
) -> None:
    response = await client.post(
        LOGIN_URL, json={"email": "not-an-email", "password": PASSWORD}
    )

    assert response.status_code == 422
