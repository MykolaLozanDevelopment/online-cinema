import math
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.accounts.models import User
from src.cart.models import Cart, CartItem
from src.movies.models import Movie
from src.orders.models import Order, OrderItem, OrderStatus
from src.orders.schemas import (
    AdminOrderListResponse,
    AdminOrderResponse,
    OrderItemResponse,
    OrderListResponse,
    OrderResponse,
)


async def get_movie_ids_by_status(
    db: AsyncSession, user_id: int, order_status: OrderStatus
) -> set[int]:
    """Return ids of movies that are in orders of the user with the given status."""
    rows = await db.scalars(
        select(OrderItem.movie_id)
        .join(Order, OrderItem.order_id == Order.id)
        .where(Order.user_id == user_id, Order.status == order_status)
    )
    return set(rows)


async def get_purchased_movie_ids(db: AsyncSession, user_id: int) -> set[int]:
    """Return ids of movies the user has already paid for."""
    return await get_movie_ids_by_status(db, user_id, OrderStatus.PAID)


async def get_blocked_movie_ids(
    db: AsyncSession, user_id: int
) -> tuple[set[int], set[int]]:
    """Return ids of movies the user has paid for and of those in pending orders.

    Both sets come from one query, so they describe the same moment: an order
    that is being paid right now cannot be missed by both of them.
    """
    rows = await db.execute(
        select(OrderItem.movie_id, Order.status)
        .join(Order, OrderItem.order_id == Order.id)
        .where(
            Order.user_id == user_id,
            Order.status.in_([OrderStatus.PAID, OrderStatus.PENDING]),
        )
    )
    purchased: set[int] = set()
    pending: set[int] = set()
    for movie_id, order_status in rows:
        (purchased if order_status == OrderStatus.PAID else pending).add(movie_id)
    return purchased, pending


async def load_order(
    db: AsyncSession, order_id: int, for_update: bool = False
) -> Order | None:
    """Load an order together with its items and movies.

    With `for_update` the order row stays locked until the end of the transaction,
    and the order is read as it is after any concurrent change has been committed.
    Use it before changing the status of the order.
    """
    statement = (
        select(Order)
        .options(selectinload(Order.items).selectinload(OrderItem.movie))
        .where(Order.id == order_id)
    )
    if for_update:
        statement = statement.with_for_update().execution_options(
            populate_existing=True
        )
    return await db.scalar(statement)


def to_response(order: Order) -> OrderResponse:
    """Convert a loaded order to its API representation."""
    return OrderResponse(
        id=order.id,
        created_at=order.created_at,
        status=order.status,
        total_amount=order.total_amount,
        items=[
            OrderItemResponse(
                movie_id=item.movie_id,
                name=item.movie.name,
                price_at_order=item.price_at_order,
            )
            for item in sorted(order.items, key=lambda item: item.id)
        ],
    )


async def create_order_from_cart(
    db: AsyncSession, user_id: int
) -> tuple[Order, list[Movie]]:
    """Create a pending order from the user's cart.

    Movies the user has already purchased are left out of the order. The total is
    calculated from the current prices, and each price is stored in the item.

    Returns:
        The new order and the movies that were left out.

    Raises:
        HTTPException: 400 if the cart is empty or has only purchased movies;
            409 if a movie is already in another pending order of the user.
    """
    # Lock the cart row first: parallel requests of the same user wait here,
    # so the checks below see the orders committed by the request that went first.
    await db.execute(
        select(Cart.id).where(Cart.user_id == user_id).with_for_update()
    )

    movies = list(
        await db.scalars(
            select(Movie)
            .join(CartItem, CartItem.movie_id == Movie.id)
            .join(Cart, CartItem.cart_id == Cart.id)
            .where(Cart.user_id == user_id)
            .order_by(CartItem.added_at, CartItem.id)
        )
    )
    if not movies:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="The cart is empty."
        )

    purchased, pending = await get_blocked_movie_ids(db, user_id)
    available = [movie for movie in movies if movie.id not in purchased]
    excluded = [movie for movie in movies if movie.id in purchased]
    if not available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All movies in the cart have already been purchased.",
        )

    duplicates = [movie.name for movie in available if movie.id in pending]
    if duplicates:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "These movies are already in a pending order: "
                + ", ".join(duplicates)
                + "."
            ),
        )

    order = Order(
        user_id=user_id,
        total_amount=sum((movie.price for movie in available), Decimal("0.00")),
        items=[
            OrderItem(movie_id=movie.id, price_at_order=movie.price)
            for movie in available
        ],
    )
    db.add(order)
    await db.commit()
    return order, excluded


async def get_user_order(
    db: AsyncSession, user_id: int, order_id: int, for_update: bool = False
) -> Order:
    """Return an order of the user.

    Raises:
        HTTPException: 404 if the order does not exist or belongs to another user.
    """
    order = await load_order(db, order_id, for_update=for_update)
    if order is None or order.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Order not found."
        )
    return order


async def list_user_orders(
    db: AsyncSession,
    user_id: int,
    page: int,
    per_page: int,
    order_status: OrderStatus | None = None,
) -> OrderListResponse:
    """Return a page of the user's orders, the newest first."""
    filters = [Order.user_id == user_id]
    if order_status is not None:
        filters.append(Order.status == order_status)

    total_items = await db.scalar(select(func.count(Order.id)).where(*filters))
    orders = await db.scalars(
        select(Order)
        .options(selectinload(Order.items).selectinload(OrderItem.movie))
        .where(*filters)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    )
    return OrderListResponse(
        items=[to_response(order) for order in orders],
        page=page,
        per_page=per_page,
        total_items=total_items,
        total_pages=math.ceil(total_items / per_page),
    )


async def cancel_order(db: AsyncSession, user_id: int, order_id: int) -> Order:
    """Cancel a pending order of the user.

    Raises:
        HTTPException: 404 if the order is not found; 400 if the order is paid
            (only a refund can undo it) or already canceled.
    """
    order = await get_user_order(db, user_id, order_id, for_update=True)

    if order.status == OrderStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A paid order can only be canceled via a refund request.",
        )
    if order.status == OrderStatus.CANCELED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The order is already canceled.",
        )

    order.status = OrderStatus.CANCELED
    await db.commit()
    return order


def _start_of_day(day: date) -> datetime:
    return datetime.combine(day, datetime.min.time(), tzinfo=timezone.utc)


async def list_all_orders(
    db: AsyncSession,
    page: int,
    per_page: int,
    user_id: int | None = None,
    order_status: OrderStatus | None = None,
    created_from: date | None = None,
    created_to: date | None = None,
) -> AdminOrderListResponse:
    """Return a page of orders of all users, the newest first.

    `created_from` and `created_to` are whole days in UTC and both are inclusive.
    """
    filters = []
    if user_id is not None:
        filters.append(Order.user_id == user_id)
    if order_status is not None:
        filters.append(Order.status == order_status)
    if created_from is not None:
        filters.append(Order.created_at >= _start_of_day(created_from))
    if created_to is not None:
        filters.append(Order.created_at < _start_of_day(created_to + timedelta(days=1)))

    total_items = await db.scalar(select(func.count(Order.id)).where(*filters))
    rows = await db.execute(
        select(Order, User.email)
        .join(User, Order.user_id == User.id)
        .options(selectinload(Order.items).selectinload(OrderItem.movie))
        .where(*filters)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    )
    return AdminOrderListResponse(
        items=[
            AdminOrderResponse(
                **to_response(order).model_dump(),
                user_id=order.user_id,
                user_email=email,
            )
            for order, email in rows
        ],
        page=page,
        per_page=per_page,
        total_items=total_items,
        total_pages=math.ceil(total_items / per_page),
    )


async def mark_order_paid(db: AsyncSession, order_id: int) -> Order:
    """Mark a pending order as paid and remove its movies from the owner's cart.

    Raises:
        HTTPException: 404 if the order is not found; 400 if it is already paid
            or canceled.
    """
    order = await load_order(db, order_id, for_update=True)
    if order is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Order not found."
        )
    if order.status == OrderStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The order is already paid.",
        )
    if order.status == OrderStatus.CANCELED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A canceled order cannot be paid.",
        )

    order.status = OrderStatus.PAID
    await db.execute(
        delete(CartItem).where(
            CartItem.movie_id.in_([item.movie_id for item in order.items]),
            CartItem.cart_id.in_(select(Cart.id).where(Cart.user_id == order.user_id)),
        )
    )
    await db.commit()
    return order
