from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import User
from src.movies.models import Movie
from src.orders.models import Order, OrderItem, OrderStatus


async def user_id_of(db: AsyncSession, email: str = "user@example.com") -> int:
    return await db.scalar(select(User.id).where(User.email == email))


async def create_order(
    db: AsyncSession,
    user_id: int,
    movies: list[Movie],
    status: OrderStatus = OrderStatus.PENDING,
) -> Order:
    """Insert an order with the given movies straight into the database."""
    order = Order(
        user_id=user_id,
        status=status,
        total_amount=sum((movie.price for movie in movies), Decimal("0.00")),
        items=[
            OrderItem(movie_id=movie.id, price_at_order=movie.price) for movie in movies
        ],
    )
    db.add(order)
    await db.commit()
    return order
