import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.email import EmailSender, get_email_sender
from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum
from src.accounts.schemas import (
    ActivateAccountRequest,
    MessageResponse,
    ResendActivationRequest,
    UserRegisterRequest,
    UserRegisterResponse,
)
from src.accounts.security import hash_password
from src.accounts.tokens import generate_token, get_expiration, is_expired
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


@router.post(
    "/activate/",
    response_model=MessageResponse,
    summary="Activate a user account",
    description=(
        "Activates the account using the email and the token sent after "
        "registration. The token is valid for 24 hours and can be used once. "
        "If it has expired, request a new one via `/accounts/resend-activation/`."
    ),
    responses={
        400: {
            "description": (
                "Invalid or expired token, unknown email, "
                "or the account is already active."
            )
        },
    },
)
async def activate(
    data: ActivateAccountRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid or expired activation token.",
    )

    user = await db.scalar(select(User).where(User.email == data.email.lower()))
    if user is None:
        raise invalid

    if user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is already active.",
        )

    activation = await db.scalar(
        select(ActivationToken).where(ActivationToken.user_id == user.id)
    )
    if activation is None or not secrets.compare_digest(
        activation.token.encode(), data.token.encode()
    ):
        raise invalid
    if is_expired(activation.expires_at):
        raise invalid

    user.is_active = True
    await db.delete(activation)
    await db.commit()

    return MessageResponse(message="User account has been activated successfully.")


@router.post(
    "/resend-activation/",
    response_model=MessageResponse,
    summary="Request a new activation token",
    description=(
        "If an inactive account exists for the given email, the old activation "
        "token is replaced with a new one (valid for 24 hours) and sent by email. "
        "The response is always the same, so it does not reveal which emails "
        "are registered."
    ),
)
async def resend_activation(
    data: ResendActivationRequest,
    db: AsyncSession = Depends(get_db),
    send_email: EmailSender = Depends(get_email_sender),
) -> MessageResponse:
    email = data.email.lower()
    user = await db.scalar(select(User).where(User.email == email))

    if user is not None and not user.is_active:
        token = generate_token()
        await db.execute(
            delete(ActivationToken).where(ActivationToken.user_id == user.id)
        )
        db.add(
            ActivationToken(user_id=user.id, token=token, expires_at=get_expiration())
        )
        await db.commit()

        try:
            await send_email(email, token)
        except Exception:
            logger.exception("Failed to send activation email to %s", email)

    return MessageResponse(
        message=(
            "If the account exists and is not active yet, "
            "a new activation email has been sent."
        )
    )
