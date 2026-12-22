import pytest
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import configure_mappers, selectinload

from src.accounts.models import User, UserGroupEnum
from src.cart.models import Cart, CartItem
from src.movies.models import Movie
from tests.accounts.helpers import create_user_in_group
from tests.movies.helpers import create_sample_movies


async def make_cart(db: AsyncSession) -> tuple[User, Cart, dict[str, Movie]]:
    user = await create_user_in_group(db, UserGroupEnum.USER, "user@example.com")
    movies, _ = await create_sample_movies(db)
    cart = Cart(user_id=user.id)
    db.add(cart)
    await db.commit()
    return user, cart, movies


async def add_item(db: AsyncSession, cart: Cart, movie: Movie) -> None:
    await db.execute(insert(CartItem).values(cart_id=cart.id, movie_id=movie.id))


async def count(db: AsyncSession, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


def test_mappers_are_configured_correctly() -> None:
    configure_mappers()


def test_table_names() -> None:
    assert Cart.__tablename__ == "carts"
    assert CartItem.__tablename__ == "cart_items"


async def test_cart_items_roundtrip(db_session: AsyncSession) -> None:
    _, cart, movies = await make_cart(db_session)
    await add_item(db_session, cart, movies["Inception"])
    await add_item(db_session, cart, movies["Titanic"])
    await db_session.commit()
    db_session.expunge_all()

    loaded = await db_session.scalar(
        select(Cart).options(selectinload(Cart.items).selectinload(CartItem.movie))
    )

    assert {item.movie.name for item in loaded.items} == {"Inception", "Titanic"}


async def test_item_gets_added_at(db_session: AsyncSession) -> None:
    _, cart, movies = await make_cart(db_session)
    await add_item(db_session, cart, movies["Inception"])
    await db_session.commit()

    assert await db_session.scalar(select(CartItem.added_at)) is not None


async def test_same_movie_cannot_be_added_to_a_cart_twice(
    db_session: AsyncSession,
) -> None:
    _, cart, movies = await make_cart(db_session)
    await add_item(db_session, cart, movies["Inception"])

    with pytest.raises(IntegrityError):
        await add_item(db_session, cart, movies["Inception"])


async def test_same_movie_can_be_in_carts_of_different_users(
    db_session: AsyncSession,
) -> None:
    _, cart, movies = await make_cart(db_session)
    other = await create_user_in_group(db_session, UserGroupEnum.USER, "other@example.com")
    other_cart = Cart(user_id=other.id)
    db_session.add(other_cart)
    await db_session.commit()

    await add_item(db_session, cart, movies["Inception"])
    await add_item(db_session, other_cart, movies["Inception"])
    await db_session.commit()

    assert await count(db_session, CartItem) == 2


async def test_user_can_have_only_one_cart(db_session: AsyncSession) -> None:
    user, _, _ = await make_cart(db_session)

    with pytest.raises(IntegrityError):
        await db_session.execute(insert(Cart).values(user_id=user.id))


async def test_item_with_unknown_movie_is_rejected(db_session: AsyncSession) -> None:
    _, cart, _ = await make_cart(db_session)

    with pytest.raises(IntegrityError):
        await db_session.execute(
            insert(CartItem).values(cart_id=cart.id, movie_id=9999)
        )


async def test_items_are_deleted_with_the_movie(db_session: AsyncSession) -> None:
    _, cart, movies = await make_cart(db_session)
    await add_item(db_session, cart, movies["Inception"])
    await db_session.commit()

    await db_session.execute(delete(Movie).where(Movie.id == movies["Inception"].id))
    await db_session.commit()

    assert await count(db_session, CartItem) == 0
    assert await count(db_session, Cart) == 1


async def test_items_are_deleted_with_the_cart(db_session: AsyncSession) -> None:
    _, cart, movies = await make_cart(db_session)
    await add_item(db_session, cart, movies["Inception"])
    await db_session.commit()

    await db_session.execute(delete(Cart).where(Cart.id == cart.id))
    await db_session.commit()

    assert await count(db_session, CartItem) == 0


async def test_cart_and_items_are_deleted_with_the_user(
    db_session: AsyncSession,
) -> None:
    user, cart, movies = await make_cart(db_session)
    await add_item(db_session, cart, movies["Inception"])
    await db_session.commit()

    await db_session.execute(delete(User).where(User.id == user.id))
    await db_session.commit()

    assert await count(db_session, Cart) == 0
    assert await count(db_session, CartItem) == 0
