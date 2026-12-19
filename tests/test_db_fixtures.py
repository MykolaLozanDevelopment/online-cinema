from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import UserGroup, UserGroupEnum


async def test_default_groups_are_seeded(db_session: AsyncSession) -> None:
    result = await db_session.scalars(select(UserGroup.name))

    assert set(result) == set(UserGroupEnum)


async def test_client_can_reach_health(client) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
