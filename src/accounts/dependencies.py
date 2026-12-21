from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.accounts.jwt_tokens import InvalidTokenError, decode_token
from src.accounts.models import User, UserGroupEnum
from src.database import get_db

bearer_scheme = HTTPBearer(
    auto_error=False,
    description="Access token received from `/accounts/login/`.",
)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Return the active user authenticated by the Bearer access token.

    Raises:
        HTTPException: 401 if the token is missing, invalid, expired, is not an
            access token, or the user no longer exists or is not active.
    """
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    try:
        user_id = decode_token(credentials.credentials, "access")
    except InvalidTokenError:
        raise unauthorized

    user = await db.scalar(
        select(User).options(selectinload(User.group)).where(User.id == user_id)
    )
    if user is None or not user.is_active:
        raise unauthorized

    return user


GROUP_RANK: dict[UserGroupEnum, int] = {
    UserGroupEnum.USER: 1,
    UserGroupEnum.MODERATOR: 2,
    UserGroupEnum.ADMIN: 3,
}


def require_group(minimum: UserGroupEnum):
    """Build a dependency that allows only users in `minimum` group or a higher one.

    Groups inherit permissions: ADMIN can do everything a MODERATOR can,
    and MODERATOR can do everything a USER can.

    Raises:
        HTTPException: 403 if the user's group is lower than `minimum`.
    """

    async def checker(user: User = Depends(get_current_user)) -> User:
        if GROUP_RANK[user.group.name] < GROUP_RANK[minimum]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions.",
            )
        return user

    return checker
