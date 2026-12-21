import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import User, UserGroup, UserGroupEnum
from src.accounts.security import verify_password
from src.accounts.services import create_admin
from tests.accounts.helpers import create_user_in_group

EMAIL = "admin@example.com"
PASSWORD = "Str0ng!Pass"


async def group_of(db: AsyncSession, email: str) -> UserGroupEnum:
    return await db.scalar(
        select(UserGroup.name)
        .join(User, User.group_id == UserGroup.id)
        .where(User.email == email)
    )


async def test_creates_active_admin(db_session: AsyncSession) -> None:
    user = await create_admin(db_session, EMAIL, PASSWORD)

    assert user.is_active is True
    assert await group_of(db_session, EMAIL) == UserGroupEnum.ADMIN
    assert verify_password(PASSWORD, user.hashed_password)


async def test_email_is_normalised_to_lowercase(db_session: AsyncSession) -> None:
    user = await create_admin(db_session, "Admin@Example.COM", PASSWORD)

    assert user.email == EMAIL


async def test_weak_password_is_rejected(db_session: AsyncSession) -> None:
    with pytest.raises(ValueError, match="at least 8 characters"):
        await create_admin(db_session, EMAIL, "weak")

    assert await db_session.scalar(select(User).where(User.email == EMAIL)) is None


async def test_existing_user_is_promoted_and_activated(
    db_session: AsyncSession,
) -> None:
    existing = await create_user_in_group(
        db_session, UserGroupEnum.USER, EMAIL, is_active=False
    )
    old_hash = existing.hashed_password

    user = await create_admin(db_session, EMAIL, "ignored-for-existing-user")

    assert user.id == existing.id
    assert user.is_active is True
    assert await group_of(db_session, EMAIL) == UserGroupEnum.ADMIN
    assert user.hashed_password == old_hash


async def test_running_twice_does_not_create_duplicates(
    db_session: AsyncSession,
) -> None:
    await create_admin(db_session, EMAIL, PASSWORD)
    await create_admin(db_session, EMAIL, PASSWORD)

    users = (await db_session.scalars(select(User).where(User.email == EMAIL))).all()
    assert len(users) == 1


async def test_missing_admin_group_raises(db_session: AsyncSession) -> None:
    await db_session.execute(
        UserGroup.__table__.delete().where(UserGroup.name == UserGroupEnum.ADMIN)
    )
    await db_session.commit()

    with pytest.raises(ValueError, match="ADMIN group"):
        await create_admin(db_session, EMAIL, PASSWORD)
