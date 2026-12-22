from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.accounts.dependencies import require_group
from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum
from src.accounts.schemas import ChangeGroupRequest, CurrentUserResponse
from src.database import get_db

router = APIRouter(prefix="/admin", tags=["Admin"])

not_found = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
)


async def _get_user(db: AsyncSession, user_id: int) -> User:
    user = await db.scalar(
        select(User).options(selectinload(User.group)).where(User.id == user_id)
    )
    if user is None:
        raise not_found
    return user


@router.patch(
    "/users/{user_id}/group/",
    response_model=CurrentUserResponse,
    summary="Change the group of a user",
    description=(
        "Moves the user to the given group (USER, MODERATOR or ADMIN). "
        "Available only to administrators. An administrator cannot change "
        "their own group."
    ),
    responses={
        400: {"description": "An administrator tried to change their own group."},
        401: {"description": "Missing, invalid or expired access token."},
        403: {"description": "Only administrators can change groups."},
        404: {"description": "User not found."},
        422: {"description": "Unknown group name."},
    },
)
async def change_user_group(
    user_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    data: ChangeGroupRequest,
    admin: User = Depends(require_group(UserGroupEnum.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserResponse:
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot change their own group.",
        )

    user = await _get_user(db, user_id)
    group_id = await db.scalar(select(UserGroup.id).where(UserGroup.name == data.group))
    user.group_id = group_id
    await db.commit()

    return CurrentUserResponse(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        group=data.group.value,
    )


@router.post(
    "/users/{user_id}/activate/",
    response_model=CurrentUserResponse,
    summary="Activate a user account manually",
    description=(
        "Activates the account without the activation token and removes the "
        "pending token. Available only to administrators."
    ),
    responses={
        400: {"description": "The account is already active."},
        401: {"description": "Missing, invalid or expired access token."},
        403: {"description": "Only administrators can activate accounts."},
        404: {"description": "User not found."},
    },
)
async def activate_user(
    user_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    admin: User = Depends(require_group(UserGroupEnum.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserResponse:
    user = await _get_user(db, user_id)

    if user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is already active.",
        )

    user.is_active = True
    await db.execute(delete(ActivationToken).where(ActivationToken.user_id == user.id))
    await db.commit()

    return CurrentUserResponse(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        group=user.group.name.value,
    )
