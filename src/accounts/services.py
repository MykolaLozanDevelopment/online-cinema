from datetime import datetime, timezone

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import ActivationToken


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
