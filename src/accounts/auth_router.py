from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.jwt_tokens import create_access_token, create_refresh_token
from src.accounts.models import RefreshToken, User
from src.accounts.schemas import LoginRequest, TokenPairResponse
from src.accounts.security import hash_password, verify_password
from src.database import get_db

router = APIRouter(prefix="/accounts", tags=["Accounts"])

# Verified when the email is unknown, so the response time does not reveal
# whether an account with this email exists.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


@router.post(
    "/login/",
    response_model=TokenPairResponse,
    summary="Log in and get a pair of JWT tokens",
    description=(
        "Checks the credentials and returns an access token (valid for 15 minutes) "
        "and a refresh token (valid for 7 days). The refresh token is stored on the "
        "server and can be revoked via logout. The account must be activated first. "
        "Wrong email and wrong password give the same response."
    ),
    responses={
        401: {"description": "Invalid email or password."},
        403: {"description": "The account is not activated."},
    },
)
async def login(
    data: LoginRequest, db: AsyncSession = Depends(get_db)
) -> TokenPairResponse:
    user = await db.scalar(select(User).where(User.email == data.email.lower()))

    hashed_password = user.hashed_password if user else _DUMMY_HASH
    password_is_valid = verify_password(data.password, hashed_password)

    if user is None or not password_is_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is not activated.",
        )

    access_token = create_access_token(user.id)
    refresh_token, expires_at = create_refresh_token(user.id)
    db.add(RefreshToken(user_id=user.id, token=refresh_token, expires_at=expires_at))
    await db.commit()

    return TokenPairResponse(access_token=access_token, refresh_token=refresh_token)
