from datetime import datetime, timedelta, timezone

from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import ActivationToken, User

REGISTER_URL = "/accounts/register/"
ACTIVATE_URL = "/accounts/activate/"
RESEND_URL = "/accounts/resend-activation/"
EMAIL = "user@example.com"


async def register_user(client: AsyncClient) -> None:
    response = await client.post(
        REGISTER_URL, json={"email": EMAIL, "password": "Str0ng!Pass"}
    )
    assert response.status_code == 201


async def is_active(db_session: AsyncSession) -> bool:
    return await db_session.scalar(select(User.is_active).where(User.email == EMAIL))


async def test_activate_with_valid_token(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_user(client)
    token = sent_emails[0][1]

    response = await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": token})

    assert response.status_code == 200
    assert await is_active(db_session) is True


async def test_activation_token_is_deleted_after_use(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_user(client)
    token = sent_emails[0][1]

    await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": token})

    assert await db_session.scalar(select(ActivationToken)) is None


async def test_activate_with_wrong_token_returns_400(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_user(client)

    response = await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": "wrong"})

    assert response.status_code == 400
    assert await is_active(db_session) is False


async def test_activate_with_expired_token_returns_400(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_user(client)
    token = sent_emails[0][1]
    await db_session.execute(
        update(ActivationToken).values(
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1)
        )
    )
    await db_session.commit()

    response = await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": token})

    assert response.status_code == 400
    assert await is_active(db_session) is False


async def test_activate_unknown_email_returns_400(
    client: AsyncClient, sent_emails
) -> None:
    response = await client.post(
        ACTIVATE_URL, json={"email": "nobody@example.com", "token": "whatever"}
    )

    assert response.status_code == 400


async def test_activate_already_active_user_returns_400(
    client: AsyncClient, sent_emails
) -> None:
    await register_user(client)
    token = sent_emails[0][1]
    await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": token})

    response = await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": token})

    assert response.status_code == 400
    assert "already active" in response.json()["detail"]


async def test_resend_replaces_token_and_sends_email(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_user(client)
    old_token = sent_emails[0][1]

    response = await client.post(RESEND_URL, json={"email": EMAIL})

    assert response.status_code == 200
    assert len(sent_emails) == 2
    new_token = sent_emails[1][1]
    assert new_token != old_token
    assert await db_session.scalar(select(ActivationToken.token)) == new_token


async def test_old_token_does_not_work_after_resend(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_user(client)
    old_token = sent_emails[0][1]
    await client.post(RESEND_URL, json={"email": EMAIL})

    response = await client.post(
        ACTIVATE_URL, json={"email": EMAIL, "token": old_token}
    )

    assert response.status_code == 400


async def test_new_token_after_resend_activates_account(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await register_user(client)
    await client.post(RESEND_URL, json={"email": EMAIL})
    new_token = sent_emails[1][1]

    response = await client.post(
        ACTIVATE_URL, json={"email": EMAIL, "token": new_token}
    )

    assert response.status_code == 200
    assert await is_active(db_session) is True


async def test_resend_for_unknown_email_gives_same_response_and_sends_nothing(
    client: AsyncClient, sent_emails
) -> None:
    await register_user(client)
    known = await client.post(RESEND_URL, json={"email": EMAIL})

    unknown = await client.post(RESEND_URL, json={"email": "nobody@example.com"})

    assert unknown.status_code == 200
    assert unknown.json() == known.json()
    assert len(sent_emails) == 2  # register + resend for the known email only


async def test_resend_for_active_user_sends_nothing(
    client: AsyncClient, sent_emails
) -> None:
    await register_user(client)
    await client.post(
        ACTIVATE_URL, json={"email": EMAIL, "token": sent_emails[0][1]}
    )

    response = await client.post(RESEND_URL, json={"email": EMAIL})

    assert response.status_code == 200
    assert len(sent_emails) == 1


async def test_activate_with_non_ascii_token_returns_400(
    client: AsyncClient, sent_emails
) -> None:
    await register_user(client)

    response = await client.post(ACTIVATE_URL, json={"email": EMAIL, "token": "токен"})

    assert response.status_code == 400
