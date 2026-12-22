from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.cart.models import Cart, CartItem
from src.cart.schemas import CartItemResponse, CartResponse
from src.movies.models import Movie
from src.movies.schemas import GenreResponse


async def get_or_create_cart_id(db: AsyncSession, user_id: int) -> int:
    """Return the id of the user's cart, creating the cart if it does not exist."""
    await db.execute(
        insert(Cart)
        .values(user_id=user_id)
        .on_conflict_do_nothing(index_elements=[Cart.user_id])
    )
    return await db.scalar(select(Cart.id).where(Cart.user_id == user_id))


async def get_cart(db: AsyncSession, user_id: int) -> CartResponse:
    """Return the contents of the user's cart (empty if the user has no cart)."""
    cart_items = await db.scalars(
        select(CartItem)
        .join(Cart, CartItem.cart_id == Cart.id)
        .where(Cart.user_id == user_id)
        .options(selectinload(CartItem.movie).selectinload(Movie.genres))
        .order_by(CartItem.added_at, CartItem.id)
    )

    items = [
        CartItemResponse(
            movie_id=item.movie_id,
            name=item.movie.name,
            year=item.movie.year,
            price=item.movie.price,
            genres=[
                GenreResponse.model_validate(genre)
                for genre in sorted(item.movie.genres, key=lambda genre: genre.name)
            ],
            added_at=item.added_at,
        )
        for item in cart_items
    ]
    return CartResponse(
        items=items,
        total_items=len(items),
        total_price=sum((item.price for item in items), Decimal("0.00")),
    )
