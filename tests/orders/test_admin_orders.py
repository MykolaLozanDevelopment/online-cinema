from datetime import datetime, timezone

from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import UserGroupEnum
from src.orders.models import Order, OrderStatus
from tests.cart.test_cart_admin import staff
from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth
from tests.orders.helpers import create_order, user_id_of

URL = "/admin/orders/"


def utc(year: int, month: int, day: int, hour: int = 12, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


async def set_created_at(db: AsyncSession, order: Order, moment: datetime) -> None:
    await db.execute(update(Order).where(Order.id == order.id).values(created_at=moment))
    await db.commit()


async def create_customers(client: AsyncClient, db: AsyncSession) -> tuple[int, int]:
    await auth(client, db, "first@example.com")
    await auth(client, db, "second@example.com")
    return (
        await user_id_of(db, "first@example.com"),
        await user_id_of(db, "second@example.com"),
    )


def ids(response) -> list[int]:
    return [order["id"] for order in response.json()["items"]]


async def test_moderator_sees_orders_of_all_users(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first_id, second_id = await create_customers(client, db_session)
    first = await create_order(db_session, first_id, [movies["Inception"]])
    second = await create_order(
        db_session, second_id, [movies["Titanic"]], OrderStatus.PAID
    )
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.get(URL, headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert ids(response) == [second.id, first.id]
    assert [order["user_email"] for order in body["items"]] == [
        "second@example.com",
        "first@example.com",
    ]
    assert body["items"][0]["user_id"] == second_id
    assert body["items"][0]["items"][0]["name"] == "Titanic"
    assert body["items"][0]["total_amount"] == "6.99"
    assert body["total_items"] == 2


async def test_admin_also_sees_orders(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first_id, _ = await create_customers(client, db_session)
    await create_order(db_session, first_id, [movies["Inception"]])
    headers = await staff(client, db_session, UserGroupEnum.ADMIN)

    assert (await client.get(URL, headers=headers)).json()["total_items"] == 1


async def test_regular_user_cannot_list_all_orders(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    assert (await client.get(URL, headers=headers)).status_code == 403


async def test_listing_requires_authentication(client: AsyncClient) -> None:
    assert (await client.get(URL)).status_code == 401


async def test_filter_by_user(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    first_id, second_id = await create_customers(client, db_session)
    await create_order(db_session, first_id, [movies["Inception"]])
    second = await create_order(db_session, second_id, [movies["Titanic"]])
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.get(URL, params={"user_id": second_id}, headers=headers)

    assert ids(response) == [second.id]


async def test_filter_by_status(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    first_id, _ = await create_customers(client, db_session)
    await create_order(db_session, first_id, [movies["Inception"]], OrderStatus.PENDING)
    paid = await create_order(db_session, first_id, [movies["Titanic"]], OrderStatus.PAID)
    await create_order(db_session, first_id, [movies["Avatar"]], OrderStatus.CANCELED)
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.get(URL, params={"status": "paid"}, headers=headers)

    assert ids(response) == [paid.id]


async def test_filter_by_dates_includes_whole_days(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    user_id, _ = await create_customers(client, db_session)
    early = await create_order(db_session, user_id, [movies["Inception"]])
    middle = await create_order(db_session, user_id, [movies["Titanic"]])
    late = await create_order(db_session, user_id, [movies["Avatar"]])
    await set_created_at(db_session, early, utc(2026, 1, 10))
    await set_created_at(db_session, middle, utc(2026, 1, 15, 23, 30))
    await set_created_at(db_session, late, utc(2026, 1, 20))
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    both = await client.get(
        URL, params={"created_from": "2026-01-11", "created_to": "2026-01-15"}, headers=headers
    )
    only_from = await client.get(URL, params={"created_from": "2026-01-15"}, headers=headers)
    only_to = await client.get(URL, params={"created_to": "2026-01-10"}, headers=headers)

    assert ids(both) == [middle.id]
    assert ids(only_from) == [late.id, middle.id]
    assert ids(only_to) == [early.id]


async def test_filters_can_be_combined(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first_id, second_id = await create_customers(client, db_session)
    await create_order(db_session, first_id, [movies["Inception"]], OrderStatus.PAID)
    match = await create_order(db_session, second_id, [movies["Titanic"]], OrderStatus.PAID)
    await create_order(db_session, second_id, [movies["Avatar"]], OrderStatus.PENDING)
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.get(
        URL, params={"user_id": second_id, "status": "paid"}, headers=headers
    )

    assert ids(response) == [match.id]


async def test_pagination(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    user_id, _ = await create_customers(client, db_session)
    for title in ("Inception", "Titanic", "Avatar"):
        await create_order(db_session, user_id, [movies[title]])
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    body = (
        await client.get(URL, params={"per_page": 2, "page": 2}, headers=headers)
    ).json()

    assert body["total_items"] == 3
    assert body["total_pages"] == 2
    assert len(body["items"]) == 1


async def test_empty_result(client: AsyncClient, db_session: AsyncSession) -> None:
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.get(URL, headers=headers)

    assert response.json()["items"] == []
    assert response.json()["total_pages"] == 0


async def test_invalid_filters_return_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)
    invalid = [
        {"status": "refunded"},
        {"user_id": 0},
        {"user_id": 99999999999},
        {"page": 0},
        {"per_page": 21},
        {"created_from": "yesterday"},
        {"created_from": "1999-12-31"},
        {"created_to": "2101-01-01"},
        {"created_from": "2026-02-01", "created_to": "2026-01-01"},
    ]

    for params in invalid:
        response = await client.get(URL, params=params, headers=headers)
        assert response.status_code == 422, params
