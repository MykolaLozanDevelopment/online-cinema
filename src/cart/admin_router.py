from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import require_group
from src.accounts.models import User, UserGroupEnum
from src.cart.schemas import CartResponse
from src.cart.services import get_cart
from src.database import get_db

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get(
    "/users/{user_id}/cart/",
    response_model=CartResponse,
    summary="View the cart of a user",
    description=(
        "Returns the contents of the cart of the given user, for analysis or "
        "troubleshooting. Available to moderators and administrators. A user "
        "without a cart gives an empty list. The cart is not changed."
    ),
    dependencies=[Depends(require_group(UserGroupEnum.MODERATOR))],
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        403: {"description": "Only moderators and administrators can view carts."},
        404: {"description": "User not found."},
        422: {"description": "Invalid user id."},
    },
)
async def view_user_cart(
    user_id: Annotated[int, Path(ge=1, le=2_147_483_647)],
    db: AsyncSession = Depends(get_db),
) -> CartResponse:
    exists = await db.scalar(select(User.id).where(User.id == user_id))
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
        )
    return await get_cart(db, user_id)
