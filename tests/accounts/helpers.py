from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import User, UserGroup, UserGroupEnum
from src.accounts.security import hash_password

EMAIL = "user@example.com"
PASSWORD = "Str0ng!Pass"


async def register_and_login(
    client: AsyncClient, sent_emails: list[tuple[str, str]]
) -> dict:
    """Register, activate and log in the test user; return the token pair."""
    await client.post(
        "/accounts/register/", json={"email": EMAIL, "password": PASSWORD}
    )
    await client.post(
        "/accounts/activate/", json={"email": EMAIL, "token": sent_emails[-1][1]}
    )
    response = await client.post(
        "/accounts/login/", json={"email": EMAIL, "password": PASSWORD}
    )
    return response.json()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def create_user_in_group(
    db: AsyncSession,
    group: UserGroupEnum,
    email: str,
    is_active: bool = True,
) -> User:
    """Insert a user straight into the database with the given group."""
    group_id = await db.scalar(select(UserGroup.id).where(UserGroup.name == group))
    user = User(
        email=email,
        hashed_password=hash_password(PASSWORD),
        is_active=is_active,
        group_id=group_id,
    )
    db.add(user)
    await db.commit()
    return user


async def login_as(client: AsyncClient, email: str) -> str:
    """Log in an existing user with the default password; return the access token."""
    response = await client.post(
        "/accounts/login/", json={"email": email, "password": PASSWORD}
    )
    return response.json()["access_token"]
