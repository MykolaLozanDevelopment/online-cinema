from decimal import Decimal

import pytest
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import configure_mappers, selectinload

from src.accounts.models import User, UserGroupEnum
from src.movies.models import Movie
from src.orders.models import Order, OrderItem, OrderStatus
from tests.accounts.helpers import create_user_in_group
from tests.movies.helpers import create_sample_movies


async def make_order(
    db: AsyncSession, status: OrderStatus = OrderStatus.PENDING
) -> tuple[User, Order, dict[str, Movie]]:
    user = await create_user_in_group(db, UserGroupEnum.USER, "user@example.com")
    movies, _ = await create_sample_movies(db)
    order = Order(
        user_id=user.id,
        status=status,
        total_amount=Decimal("16.98"),
        items=[
            OrderItem(movie=movies["Inception"], price_at_order=Decimal("9.99")),
            OrderItem(movie=movies["Titanic"], price_at_order=Decimal("6.99")),
        ],
    )
    db.add(order)
    await db.commit()
    return user, order, movies


async def count(db: AsyncSession, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


def test_mappers_are_configured_correctly() -> None:
    configure_mappers()


def test_table_names_and_status_values() -> None:
    assert Order.__tablename__ == "orders"
    assert OrderItem.__tablename__ == "order_items"
    assert {status.value for status in OrderStatus} == {"pending", "paid", "canceled"}


async def test_order_defaults_to_pending_and_gets_created_at(
    db_session: AsyncSession,
) -> None:
    user = await create_user_in_group(db_session, UserGroupEnum.USER, "user@example.com")
    await db_session.execute(
        insert(Order).values(user_id=user.id, total_amount=Decimal("5.00"))
    )
    await db_session.commit()

    order = await db_session.scalar(select(Order))

    assert order.status == OrderStatus.PENDING
    assert order.created_at is not None


@pytest.mark.parametrize("status", list(OrderStatus))
async def test_every_status_can_be_stored(
    db_session: AsyncSession, status: OrderStatus
) -> None:
    await make_order(db_session, status)
    db_session.expunge_all()

    assert await db_session.scalar(select(Order.status)) == status


async def test_order_items_roundtrip(db_session: AsyncSession) -> None:
    await make_order(db_session)
    db_session.expunge_all()

    order = await db_session.scalar(
        select(Order).options(selectinload(Order.items).selectinload(OrderItem.movie))
    )

    assert {item.movie.name for item in order.items} == {"Inception", "Titanic"}
    assert order.total_amount == Decimal("16.98")


async def test_price_at_order_does_not_follow_the_movie_price(
    db_session: AsyncSession,
) -> None:
    _, _, movies = await make_order(db_session)

    movies["Inception"].price = Decimal("19.99")
    await db_session.commit()

    price = await db_session.scalar(
        select(OrderItem.price_at_order).where(
            OrderItem.movie_id == movies["Inception"].id
        )
    )
    assert price == Decimal("9.99")


async def test_same_movie_cannot_be_in_an_order_twice(
    db_session: AsyncSession,
) -> None:
    _, order, movies = await make_order(db_session)

    with pytest.raises(IntegrityError):
        await db_session.execute(
            insert(OrderItem).values(
                order_id=order.id,
                movie_id=movies["Inception"].id,
                price_at_order=Decimal("9.99"),
            )
        )


async def test_same_movie_can_be_in_several_orders(db_session: AsyncSession) -> None:
    user, _, movies = await make_order(db_session)
    second = Order(
        user_id=user.id,
        total_amount=Decimal("9.99"),
        items=[OrderItem(movie=movies["Inception"], price_at_order=Decimal("9.99"))],
    )
    db_session.add(second)
    await db_session.commit()

    assert await count(db_session, OrderItem) == 3


async def test_items_are_deleted_with_the_order(db_session: AsyncSession) -> None:
    _, order, _ = await make_order(db_session)

    await db_session.execute(delete(Order).where(Order.id == order.id))
    await db_session.commit()

    assert await count(db_session, OrderItem) == 0


async def test_movie_that_is_in_an_order_cannot_be_deleted(
    db_session: AsyncSession,
) -> None:
    _, _, movies = await make_order(db_session)

    with pytest.raises(IntegrityError):
        await db_session.execute(
            delete(Movie).where(Movie.id == movies["Inception"].id)
        )


async def test_movie_that_is_not_in_any_order_can_be_deleted(
    db_session: AsyncSession,
) -> None:
    _, _, movies = await make_order(db_session)

    await db_session.execute(delete(Movie).where(Movie.id == movies["Avatar"].id))
    await db_session.commit()


async def test_user_with_orders_cannot_be_deleted(db_session: AsyncSession) -> None:
    user, _, _ = await make_order(db_session)

    with pytest.raises(IntegrityError):
        await db_session.execute(delete(User).where(User.id == user.id))


async def test_order_with_unknown_user_is_rejected(db_session: AsyncSession) -> None:
    with pytest.raises(IntegrityError):
        await db_session.execute(
            insert(Order).values(user_id=9999, total_amount=Decimal("1.00"))
        )


async def test_item_with_unknown_movie_is_rejected(db_session: AsyncSession) -> None:
    _, order, _ = await make_order(db_session)

    with pytest.raises(IntegrityError):
        await db_session.execute(
            insert(OrderItem).values(
                order_id=order.id, movie_id=9999, price_at_order=Decimal("1.00")
            )
        )
