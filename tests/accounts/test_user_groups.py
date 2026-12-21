from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import require_group
from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum
from tests.accounts.helpers import bearer, create_user_in_group, login_as

ADMIN_EMAIL = "admin@example.com"
MODERATOR_EMAIL = "moderator@example.com"
USER_EMAIL = "user@example.com"


def fake_user(group: UserGroupEnum) -> SimpleNamespace:
    return SimpleNamespace(group=SimpleNamespace(name=group))


async def group_of(db: AsyncSession, email: str) -> UserGroupEnum:
    return await db.scalar(
        select(UserGroup.name).join(User, User.group_id == UserGroup.id).where(
            User.email == email
        )
    )


# ---- require_group ----


@pytest.mark.parametrize(
    ("minimum", "actual", "allowed"),
    [
        (UserGroupEnum.USER, UserGroupEnum.USER, True),
        (UserGroupEnum.USER, UserGroupEnum.MODERATOR, True),
        (UserGroupEnum.USER, UserGroupEnum.ADMIN, True),
        (UserGroupEnum.MODERATOR, UserGroupEnum.USER, False),
        (UserGroupEnum.MODERATOR, UserGroupEnum.MODERATOR, True),
        (UserGroupEnum.MODERATOR, UserGroupEnum.ADMIN, True),
        (UserGroupEnum.ADMIN, UserGroupEnum.USER, False),
        (UserGroupEnum.ADMIN, UserGroupEnum.MODERATOR, False),
        (UserGroupEnum.ADMIN, UserGroupEnum.ADMIN, True),
    ],
)
async def test_require_group_respects_inheritance(
    minimum: UserGroupEnum, actual: UserGroupEnum, allowed: bool
) -> None:
    checker = require_group(minimum)
    user = fake_user(actual)

    if allowed:
        assert await checker(user) is user
    else:
        with pytest.raises(HTTPException) as exc_info:
            await checker(user)
        assert exc_info.value.status_code == 403


# ---- change group ----


async def test_admin_can_change_user_group(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    target = await create_user_in_group(db_session, UserGroupEnum.USER, USER_EMAIL)
    token = await login_as(client, ADMIN_EMAIL)

    response = await client.patch(
        f"/admin/users/{target.id}/group/",
        json={"group": "MODERATOR"},
        headers=bearer(token),
    )

    assert response.status_code == 200
    assert response.json()["group"] == "MODERATOR"
    assert await group_of(db_session, USER_EMAIL) == UserGroupEnum.MODERATOR


async def test_admin_can_promote_to_admin(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    target = await create_user_in_group(db_session, UserGroupEnum.USER, USER_EMAIL)
    token = await login_as(client, ADMIN_EMAIL)

    await client.patch(
        f"/admin/users/{target.id}/group/",
        json={"group": "ADMIN"},
        headers=bearer(token),
    )

    assert await group_of(db_session, USER_EMAIL) == UserGroupEnum.ADMIN


async def test_moderator_cannot_change_group(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.MODERATOR, MODERATOR_EMAIL)
    target = await create_user_in_group(db_session, UserGroupEnum.USER, USER_EMAIL)
    token = await login_as(client, MODERATOR_EMAIL)

    response = await client.patch(
        f"/admin/users/{target.id}/group/",
        json={"group": "ADMIN"},
        headers=bearer(token),
    )

    assert response.status_code == 403
    assert await group_of(db_session, USER_EMAIL) == UserGroupEnum.USER


async def test_regular_user_cannot_change_group(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    user = await create_user_in_group(db_session, UserGroupEnum.USER, USER_EMAIL)
    token = await login_as(client, USER_EMAIL)

    response = await client.patch(
        f"/admin/users/{user.id}/group/",
        json={"group": "ADMIN"},
        headers=bearer(token),
    )

    assert response.status_code == 403
    assert await group_of(db_session, USER_EMAIL) == UserGroupEnum.USER


async def test_change_group_without_auth_returns_401(client: AsyncClient) -> None:
    response = await client.patch("/admin/users/1/group/", json={"group": "ADMIN"})

    assert response.status_code == 401


async def test_change_group_of_unknown_user_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    token = await login_as(client, ADMIN_EMAIL)

    response = await client.patch(
        "/admin/users/99999/group/", json={"group": "USER"}, headers=bearer(token)
    )

    assert response.status_code == 404


async def test_admin_cannot_change_own_group(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    admin = await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    token = await login_as(client, ADMIN_EMAIL)

    response = await client.patch(
        f"/admin/users/{admin.id}/group/",
        json={"group": "USER"},
        headers=bearer(token),
    )

    assert response.status_code == 400
    assert await group_of(db_session, ADMIN_EMAIL) == UserGroupEnum.ADMIN


async def test_unknown_group_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    target = await create_user_in_group(db_session, UserGroupEnum.USER, USER_EMAIL)
    token = await login_as(client, ADMIN_EMAIL)

    response = await client.patch(
        f"/admin/users/{target.id}/group/",
        json={"group": "SUPERUSER"},
        headers=bearer(token),
    )

    assert response.status_code == 422


# ---- manual activation ----


async def test_admin_can_activate_account(
    client: AsyncClient, db_session: AsyncSession, sent_emails
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    await client.post(
        "/accounts/register/", json={"email": USER_EMAIL, "password": "Str0ng!Pass"}
    )
    target_id = await db_session.scalar(select(User.id).where(User.email == USER_EMAIL))
    token = await login_as(client, ADMIN_EMAIL)

    response = await client.post(
        f"/admin/users/{target_id}/activate/", headers=bearer(token)
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is True
    assert await db_session.scalar(select(ActivationToken)) is None
    assert await login_as(client, USER_EMAIL)


async def test_activating_active_account_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    target = await create_user_in_group(db_session, UserGroupEnum.USER, USER_EMAIL)
    token = await login_as(client, ADMIN_EMAIL)

    response = await client.post(
        f"/admin/users/{target.id}/activate/", headers=bearer(token)
    )

    assert response.status_code == 400


async def test_activate_unknown_user_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.ADMIN, ADMIN_EMAIL)
    token = await login_as(client, ADMIN_EMAIL)

    response = await client.post("/admin/users/99999/activate/", headers=bearer(token))

    assert response.status_code == 404


async def test_moderator_cannot_activate_account(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_user_in_group(db_session, UserGroupEnum.MODERATOR, MODERATOR_EMAIL)
    target = await create_user_in_group(
        db_session, UserGroupEnum.USER, USER_EMAIL, is_active=False
    )
    token = await login_as(client, MODERATOR_EMAIL)

    response = await client.post(
        f"/admin/users/{target.id}/activate/", headers=bearer(token)
    )

    assert response.status_code == 403
    assert (
        await db_session.scalar(select(User.is_active).where(User.id == target.id))
        is False
    )


async def test_activate_without_auth_returns_401(client: AsyncClient) -> None:
    response = await client.post("/admin/users/1/activate/")

    assert response.status_code == 401
