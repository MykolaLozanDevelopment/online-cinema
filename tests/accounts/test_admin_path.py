import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import UserGroupEnum
from tests.accounts.helpers import bearer, create_user_in_group, login_as


@pytest.mark.parametrize("user_id", ["0", "-5", "abc", "99999999999"])
async def test_invalid_user_id_returns_422(
    client: AsyncClient, db_session: AsyncSession, user_id: str
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, "admin@example.com")
    headers = bearer(await login_as(client, "admin@example.com"))

    group = await client.patch(
        f"/admin/users/{user_id}/group/", json={"group": "USER"}, headers=headers
    )
    activate = await client.post(f"/admin/users/{user_id}/activate/", headers=headers)

    assert group.status_code == 422
    assert activate.status_code == 422
