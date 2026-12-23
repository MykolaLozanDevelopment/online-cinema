from decimal import Decimal

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.orders.models import Order, OrderStatus
from tests.cart.test_cart import CART_URL, add
from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth
from tests.orders.helpers import create_order, user_id_of

URL = "/orders/"


async def orders_count(db: AsyncSession) -> int:
    return await db.scalar(select(func.count()).select_from(Order))


async def test_order_is_created_from_the_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await add(client, headers, movies["Titanic"].id)

    response = await client.post(URL, headers=headers)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "pending"
    assert body["total_amount"] == "16.98"
    assert body["created_at"]
    assert [item["name"] for item in body["items"]] == ["Inception", "Titanic"]
    assert [item["price_at_order"] for item in body["items"]] == ["9.99", "6.99"]
    assert body["excluded_movies"] == []


async def test_total_uses_the_current_prices(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await add(client, headers, movies["Titanic"].id)
    movies["Inception"].price = Decimal("19.99")
    await db_session.commit()

    body = (await client.post(URL, headers=headers)).json()

    assert body["total_amount"] == "26.98"
    assert body["items"][0]["price_at_order"] == "19.99"


async def test_cart_is_kept_until_the_order_is_paid(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await client.post(URL, headers=headers)

    cart = (await client.get(CART_URL, headers=headers)).json()

    assert cart["total_items"] == 1


async def test_empty_cart_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    response = await client.post(URL, headers=headers)

    assert response.status_code == 400
    assert await orders_count(db_session) == 0


async def test_cleared_cart_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await client.delete(CART_URL, headers=headers)

    assert (await client.post(URL, headers=headers)).status_code == 400


async def test_purchased_movies_are_left_out_with_a_notification(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await add(client, headers, movies["Titanic"].id)
    await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"]], OrderStatus.PAID
    )

    response = await client.post(URL, headers=headers)

    assert response.status_code == 201
    body = response.json()
    assert [item["name"] for item in body["items"]] == ["Titanic"]
    assert body["total_amount"] == "6.99"
    assert [(m["movie_id"], m["name"]) for m in body["excluded_movies"]] == [
        (movies["Inception"].id, "Inception")
    ]
    assert body["excluded_movies"][0]["reason"]


async def test_cart_with_only_purchased_movies_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"]], OrderStatus.PAID
    )

    response = await client.post(URL, headers=headers)

    assert response.status_code == 400
    assert await orders_count(db_session) == 1


async def test_movie_in_a_pending_order_returns_409(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await add(client, headers, movies["Titanic"].id)
    await create_order(db_session, await user_id_of(db_session), [movies["Inception"]])

    response = await client.post(URL, headers=headers)

    assert response.status_code == 409
    assert "Inception" in response.json()["detail"]
    assert await orders_count(db_session) == 1


async def test_ordering_twice_without_changes_returns_409(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await client.post(URL, headers=headers)

    response = await client.post(URL, headers=headers)

    assert response.status_code == 409
    assert await orders_count(db_session) == 1


async def test_canceled_order_does_not_block_a_new_one(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await create_order(
        db_session,
        await user_id_of(db_session),
        [movies["Inception"]],
        OrderStatus.CANCELED,
    )

    assert (await client.post(URL, headers=headers)).status_code == 201


async def test_pending_order_of_another_user_does_not_block(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    await add(client, first, movies["Inception"].id)
    await add(client, second, movies["Inception"].id)
    await client.post(URL, headers=first)

    assert (await client.post(URL, headers=second)).status_code == 201


async def test_purchases_of_another_user_do_not_exclude_movies(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    await add(client, second, movies["Inception"].id)
    await create_order(
        db_session,
        await user_id_of(db_session, "first@example.com"),
        [movies["Inception"]],
        OrderStatus.PAID,
    )

    body = (await client.post(URL, headers=second)).json()

    assert [item["name"] for item in body["items"]] == ["Inception"]
    assert body["excluded_movies"] == []
    assert first


async def test_creating_an_order_requires_authentication(
    client: AsyncClient,
) -> None:
    assert (await client.post(URL)).status_code == 401
