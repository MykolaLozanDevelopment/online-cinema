from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum
from src.accounts.services import delete_expired_activation_tokens


async def create_user_with_token(
    db: AsyncSession, email: str, expires_at: datetime
) -> None:
    group_id = await db.scalar(
        select(UserGroup.id).where(UserGroup.name == UserGroupEnum.USER)
    )
    user = User(email=email, hashed_password="hash", group_id=group_id)
    db.add(user)
    await db.flush()
    db.add(ActivationToken(user_id=user.id, token=f"token-{email}", expires_at=expires_at))
    await db.commit()


async def count(db: AsyncSession, model: type) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def test_deletes_only_expired_tokens(db_session: AsyncSession) -> None:
    now = datetime.now(timezone.utc)
    await create_user_with_token(db_session, "old@example.com", now - timedelta(hours=1))
    await create_user_with_token(db_session, "new@example.com", now + timedelta(hours=1))

    deleted = await delete_expired_activation_tokens(db_session)

    assert deleted == 1
    remaining = await db_session.scalars(select(ActivationToken.token))
    assert list(remaining) == ["token-new@example.com"]


async def test_users_are_not_deleted(db_session: AsyncSession) -> None:
    now = datetime.now(timezone.utc)
    await create_user_with_token(db_session, "old@example.com", now - timedelta(hours=1))

    await delete_expired_activation_tokens(db_session)

    assert await count(db_session, User) == 1


async def test_returns_zero_when_nothing_expired(db_session: AsyncSession) -> None:
    now = datetime.now(timezone.utc)
    await create_user_with_token(db_session, "new@example.com", now + timedelta(hours=1))

    deleted = await delete_expired_activation_tokens(db_session)

    assert deleted == 0
    assert await count(db_session, ActivationToken) == 1


async def test_returns_zero_on_empty_table(db_session: AsyncSession) -> None:
    assert await delete_expired_activation_tokens(db_session) == 0


async def test_custom_now_is_respected(db_session: AsyncSession) -> None:
    now = datetime.now(timezone.utc)
    await create_user_with_token(db_session, "soon@example.com", now + timedelta(hours=1))

    deleted = await delete_expired_activation_tokens(
        db_session, now=now + timedelta(hours=2)
    )

    assert deleted == 1
