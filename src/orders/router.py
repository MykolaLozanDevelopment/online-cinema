from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.database import get_db
from src.orders.models import OrderStatus
from src.orders.schemas import (
    ExcludedMovie,
    OrderCreatedResponse,
    OrderListResponse,
    OrderResponse,
)
from src.orders.services import (
    cancel_order,
    create_order_from_cart,
    get_user_order,
    list_user_orders,
    load_order,
    to_response,
)

router = APIRouter(prefix="/orders", tags=["Orders"])

OrderId = Annotated[int, Path(ge=1, le=2_147_483_647, description="Order id.")]


@router.post(
    "/",
    response_model=OrderCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place an order from the cart",
    description=(
        "Creates an order with status `pending` from the movies in the cart of the "
        "authenticated user. The total is calculated from the current prices, and "
        "the price of every movie is stored in the order.\n\n"
        "- Movies the user has already purchased are left out and listed in "
        "`excluded_movies`.\n"
        "- The cart stays unchanged until the order is paid.\n"
        "- A pending order can be canceled before payment."
    ),
    responses={
        400: {
            "description": (
                "The cart is empty, or all its movies have already been purchased."
            )
        },
        401: {"description": "Missing, invalid or expired access token."},
        409: {"description": "A movie is already in another pending order."},
    },
)
async def create_order(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> OrderCreatedResponse:
    order, excluded = await create_order_from_cart(db, user.id)
    loaded = await load_order(db, order.id)

    return OrderCreatedResponse(
        **to_response(loaded).model_dump(),
        excluded_movies=[
            ExcludedMovie(
                movie_id=movie.id,
                name=movie.name,
                reason="The movie has already been purchased.",
            )
            for movie in excluded
        ],
    )


@router.get(
    "/",
    response_model=OrderListResponse,
    summary="List my orders",
    description=(
        "Returns the orders of the authenticated user, the newest first. Each order "
        "has its date and time, the list of movies with the prices at the time of "
        "ordering, the total amount and the status (`pending`, `paid` or "
        "`canceled`). Use `status` to show orders with one status only."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        422: {"description": "Invalid page, per_page or status."},
    },
)
async def list_orders(
    page: int = Query(1, ge=1, description="Page number, starting from 1."),
    per_page: int = Query(10, ge=1, le=20, description="Orders per page (1-20)."),
    order_status: OrderStatus | None = Query(
        None, alias="status", description="Only orders with this status."
    ),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderListResponse:
    return await list_user_orders(db, user.id, page, per_page, order_status)


@router.get(
    "/{order_id}/",
    response_model=OrderResponse,
    summary="Get one of my orders",
    description="Returns an order of the authenticated user with its movies and prices.",
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Order not found or it belongs to another user."},
        422: {"description": "Invalid order id."},
    },
)
async def get_order(
    order_id: OrderId,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    return to_response(await get_user_order(db, user.id, order_id))


@router.post(
    "/{order_id}/cancel/",
    response_model=OrderResponse,
    summary="Cancel a pending order",
    description=(
        "Cancels an order of the authenticated user that has not been paid yet "
        "(status `pending`). A paid order cannot be canceled this way: it can only "
        "be canceled via a refund request. After cancelation the movies can be "
        "ordered again."
    ),
    responses={
        400: {"description": "The order is paid or already canceled."},
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Order not found or it belongs to another user."},
        422: {"description": "Invalid order id."},
    },
)
async def cancel_pending_order(
    order_id: OrderId,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> OrderResponse:
    return to_response(await cancel_order(db, user.id, order_id))
