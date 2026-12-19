from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import RefreshToken, User
from src.accounts.schemas import ChangePasswordRequest, MessageResponse
from src.accounts.security import hash_password, verify_password
from src.database import get_db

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
