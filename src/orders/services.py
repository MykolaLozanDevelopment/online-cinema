from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.cart.models import Cart, CartItem
from src.movies.models import Movie
from src.orders.models import Order, OrderItem, OrderStatus
from src.orders.schemas import OrderItemResponse, OrderResponse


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


async def load_order(db: AsyncSession, order_id: int) -> Order | None:
    """Load an order together with its items and movies."""
    return await db.scalar(
        select(Order)
        .options(selectinload(Order.items).selectinload(OrderItem.movie))
        .where(Order.id == order_id)
    )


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

    purchased = await get_purchased_movie_ids(db, user_id)
    available = [movie for movie in movies if movie.id not in purchased]
    excluded = [movie for movie in movies if movie.id in purchased]
    if not available:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="All movies in the cart have already been purchased.",
        )

    pending = await get_movie_ids_by_status(db, user_id, OrderStatus.PENDING)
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
