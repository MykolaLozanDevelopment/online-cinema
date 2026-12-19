import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.email import EmailSender, get_email_sender
from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum
from src.accounts.schemas import UserRegisterRequest, UserRegisterResponse
from src.accounts.security import hash_password
from src.accounts.tokens import generate_token, get_expiration
from src.database import get_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.post(
    "/register/",
    response_model=UserRegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description=(
        "Creates an inactive user account in the USER group and sends an "
        "activation email with a token valid for 24 hours. "
        "The account must be activated before it can be used to log in."
    ),
    responses={
        409: {"description": "A user with this email already exists."},
        422: {"description": "Invalid email or password does not meet complexity rules."},
    },
)
async def register(
    data: UserRegisterRequest,
    db: AsyncSession = Depends(get_db),
    send_email: EmailSender = Depends(get_email_sender),
) -> User:
    email = data.email.lower()

    existing = await db.scalar(select(User.id).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A user with the email {email} already exists.",
        )

    group_id = await db.scalar(
        select(UserGroup.id).where(UserGroup.name == UserGroupEnum.USER)
    )
    if group_id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Default user group is not configured.",
        )

    user = User(
        email=email, hashed_password=hash_password(data.password), group_id=group_id
    )
    token = generate_token()

    try:
        db.add(user)
        await db.flush()
        db.add(
            ActivationToken(user_id=user.id, token=token, expires_at=get_expiration())
        )
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A user with the email {email} already exists.",
        )

    try:
        await send_email(email, token)
    except Exception:
        # The account is created; the user can request a new activation email.
        logger.exception("Failed to send activation email to %s", email)

    return user
