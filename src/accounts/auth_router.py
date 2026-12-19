from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.jwt_tokens import (
    InvalidTokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from src.accounts.models import RefreshToken, User
from src.accounts.schemas import (
    AccessTokenResponse,
    LoginRequest,
    MessageResponse,
    RefreshTokenRequest,
    TokenPairResponse,
)
from src.accounts.security import hash_password, verify_password
from src.accounts.tokens import is_expired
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


@router.post(
    "/refresh/",
    response_model=AccessTokenResponse,
    summary="Get a new access token using a refresh token",
    description=(
        "Returns a new access token if the refresh token is valid, has not "
        "expired, has not been revoked by logout, and the account is active. "
        "The refresh token itself stays the same."
    ),
    responses={401: {"description": "Invalid, expired or revoked refresh token."}},
)
async def refresh(
    data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)
) -> AccessTokenResponse:
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired refresh token.",
    )

    try:
        user_id = decode_token(data.refresh_token, "refresh")
    except InvalidTokenError:
        raise invalid

    stored = await db.scalar(
        select(RefreshToken).where(
            RefreshToken.token == data.refresh_token,
            RefreshToken.user_id == user_id,
        )
    )
    if stored is None or is_expired(stored.expires_at):
        raise invalid

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise invalid

    return AccessTokenResponse(access_token=create_access_token(user.id))


@router.post(
    "/logout/",
    response_model=MessageResponse,
    summary="Log out (revoke the refresh token)",
    description=(
        "Deletes the given refresh token from the server, so it can no longer be "
        "used to get access tokens. Other sessions of the same user are not "
        "affected. Repeating the request with the same valid token is safe. "
        "Already issued access tokens stay valid until they expire (15 minutes)."
    ),
    responses={401: {"description": "Invalid or expired refresh token."}},
)
async def logout(
    data: RefreshTokenRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    try:
        user_id = decode_token(data.refresh_token, "refresh")
    except InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    await db.execute(
        delete(RefreshToken).where(
            RefreshToken.token == data.refresh_token,
            RefreshToken.user_id == user_id,
        )
    )
    await db.commit()

    return MessageResponse(message="Logged out successfully.")
