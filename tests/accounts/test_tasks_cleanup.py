from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts import tasks
from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum
from src.config import get_settings


async def test_cleanup_deletes_expired_tokens_from_database(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    group_id = await db_session.scalar(
        select(UserGroup.id).where(UserGroup.name == UserGroupEnum.USER)
    )
    user = User(email="old@example.com", hashed_password="hash", group_id=group_id)
    db_session.add(user)
    await db_session.flush()
    db_session.add(
        ActivationToken(
            user_id=user.id,
            token="expired",
            expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
    )
    await db_session.commit()

    # The task builds its own engine from settings, so point it at the test database.
    monkeypatch.setenv("POSTGRES_DB", f"{get_settings().POSTGRES_DB}_test")

    assert await tasks._cleanup() == 1
