from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import require_group
from src.accounts.models import UserGroupEnum
from src.database import get_db
from src.orders.models import OrderStatus
from src.orders.schemas import AdminOrderListResponse, OrderResponse
from src.orders.services import list_all_orders, mark_order_paid, to_response

router = APIRouter(prefix="/admin", tags=["Admin"])

MIN_DATE = date(2000, 1, 1)
MAX_DATE = date(2100, 12, 31)


@router.get(
    "/orders/",
    response_model=AdminOrderListResponse,
    summary="List orders of all users",
    description=(
        "Returns orders of all users, the newest first, for moderators and "
        "administrators. All filters are optional and can be combined:\n\n"
        "- `user_id`: orders of one user.\n"
        "- `status`: `pending`, `paid` or `canceled`.\n"
        "- `created_from`, `created_to`: dates in the format `YYYY-MM-DD` "
        "(UTC); both days are included.\n"
        "- `page`, `per_page`: pagination."
    ),
    dependencies=[Depends(require_group(UserGroupEnum.MODERATOR))],
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        403: {"description": "Only moderators and administrators can view orders."},
        422: {"description": "Invalid filter or pagination value."},
    },
)
async def list_orders_for_staff(
    page: int = Query(1, ge=1, description="Page number, starting from 1."),
    per_page: int = Query(10, ge=1, le=20, description="Orders per page (1-20)."),
    user_id: int | None = Query(
        None, ge=1, le=2_147_483_647, description="Only orders of this user."
    ),
    order_status: OrderStatus | None = Query(
        None, alias="status", description="Only orders with this status."
    ),
    created_from: date | None = Query(
        None, ge=MIN_DATE, le=MAX_DATE, description="Orders created on or after this day."
    ),
    created_to: date | None = Query(
        None, ge=MIN_DATE, le=MAX_DATE, description="Orders created on or before this day."
    ),
    db: AsyncSession = Depends(get_db),
) -> AdminOrderListResponse:
    if created_from and created_to and created_from > created_to:
        raise HTTPException(
            status_code=422,
            detail="created_from must not be later than created_to.",
        )
    return await list_all_orders(
        db, page, per_page, user_id, order_status, created_from, created_to
    )


@router.post(
    "/orders/{order_id}/pay/",
    response_model=OrderResponse,
    summary="Mark a pending order as paid",
    description=(
        "Replaces the payment gateway: marks a `pending` order as `paid`. The "
        "ordered movies are removed from the cart of the order's owner and cannot "
        "be ordered again. Available only to administrators."
    ),
    dependencies=[Depends(require_group(UserGroupEnum.ADMIN))],
    responses={
        400: {"description": "The order is already paid or canceled."},
        401: {"description": "Missing, invalid or expired access token."},
        403: {"description": "Only administrators can mark orders as paid."},
        404: {"description": "Order not found."},
        422: {"description": "Invalid order id."},
    },
)
async def pay_order(
    order_id: Annotated[int, Path(ge=1, le=2_147_483_647, description="Order id.")],
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    return to_response(await mark_order_paid(db, order_id))
