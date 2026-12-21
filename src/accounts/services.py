from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import ActivationToken, User, UserGroup, UserGroupEnum
from src.accounts.security import hash_password
from src.accounts.validators import validate_password_complexity


async def delete_expired_activation_tokens(
    db: AsyncSession, now: datetime | None = None
) -> int:
    """Delete all activation tokens that have already expired.

    Users are not touched: an inactive user can request a new token
    via `/accounts/resend-activation/`.

    Returns:
        The number of deleted tokens.
    """
    current = now or datetime.now(timezone.utc)
    result = await db.execute(
        delete(ActivationToken).where(ActivationToken.expires_at <= current)
    )
    await db.commit()
    return result.rowcount


async def create_admin(db: AsyncSession, email: str, password: str) -> User:
    """Create an active user in the ADMIN group, or promote an existing one.

    If a user with this email already exists, the user is moved to the ADMIN
    group and activated; the password is left unchanged.

    Raises:
        ValueError: if the password is too weak (only for a new user)
            or the ADMIN group is missing in the database.
    """
    email = email.lower()

    group_id = await db.scalar(
        select(UserGroup.id).where(UserGroup.name == UserGroupEnum.ADMIN)
    )
    if group_id is None:
        raise ValueError("ADMIN group is not configured. Run the migrations first.")

    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            hashed_password=hash_password(validate_password_complexity(password)),
            is_active=True,
            group_id=group_id,
        )
        db.add(user)
    else:
        user.group_id = group_id
        user.is_active = True

    await db.commit()
    return user
