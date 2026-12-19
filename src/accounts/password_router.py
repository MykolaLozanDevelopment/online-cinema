import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.email import EmailSender, get_password_reset_sender
from src.accounts.models import PasswordResetToken, RefreshToken, User
from src.accounts.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MessageResponse,
    ResetPasswordRequest,
)
from src.accounts.security import hash_password, verify_password
from src.accounts.tokens import (
    PASSWORD_RESET_TOKEN_TTL,
    generate_token,
    get_expiration,
    is_expired,
)
from src.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.post(
    "/change-password/",
    response_model=MessageResponse,
    summary="Change the password (old password required)",
    description=(
        "Changes the password of the authenticated user. Requires the current "
        "password. The new password must meet the complexity rules and differ from "
        "the old one. All refresh tokens of the user are revoked, so every device "
        "has to log in again; already issued access tokens stay valid until they "
        "expire (15 minutes)."
    ),
    responses={
        400: {
            "description": (
                "The old password is incorrect, "
                "or the new password equals the old one."
            )
        },
        401: {"description": "Missing, invalid or expired access token."},
        422: {"description": "The new password does not meet complexity rules."},
    },
)
async def change_password(
    data: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    if not verify_password(data.old_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Old password is incorrect.",
        )

    if data.old_password == data.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must differ from the old one.",
        )

    user.hashed_password = hash_password(data.new_password)
    await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
    await db.commit()

    return MessageResponse(message="Password changed successfully.")


@router.post(
    "/forgot-password/",
    response_model=MessageResponse,
    summary="Request a password reset email",
    description=(
        "If an active account exists for the given email, a password reset token "
        "(valid for 1 hour) is sent by email and any previous reset token is "
        "replaced. The response is always the same, so it does not reveal which "
        "emails are registered."
    ),
)
async def forgot_password(
    data: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
    send_email: EmailSender = Depends(get_password_reset_sender),
) -> MessageResponse:
    email = data.email.lower()
    user = await db.scalar(select(User).where(User.email == email))

    if user is not None and user.is_active:
        token = generate_token()
        await db.execute(
            delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
        )
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token=token,
                expires_at=get_expiration(PASSWORD_RESET_TOKEN_TTL),
            )
        )
        await db.commit()

        try:
            await send_email(email, token)
        except Exception:
            logger.exception("Failed to send password reset email to %s", email)

    return MessageResponse(
        message=(
            "If an active account with this email exists, "
            "a password reset email has been sent."
        )
    )


@router.post(
    "/reset-password/",
    response_model=MessageResponse,
    summary="Set a new password using a reset token",
    description=(
        "Sets a new password without knowing the old one, using the token from the "
        "password reset email. The token is valid for 1 hour and can be used once. "
        "All refresh tokens of the user are revoked."
    ),
    responses={
        400: {"description": "Invalid or expired token, or unknown email."},
        422: {"description": "The new password does not meet complexity rules."},
    },
)
async def reset_password(
    data: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired password reset token.",
    )

    user = await db.scalar(select(User).where(User.email == data.email.lower()))
    if user is None or not user.is_active:
        raise invalid

    reset = await db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
    )
    if (
        reset is None
        or not secrets.compare_digest(reset.token.encode(), data.token.encode())
        or is_expired(reset.expires_at)
    ):
        raise invalid

    user.hashed_password = hash_password(data.new_password)
    await db.delete(reset)
    await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
    await db.commit()

    return MessageResponse(message="Password has been reset successfully.")
