from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.orders.models import Order, OrderStatus
from tests.cart.test_cart import add
from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth
from tests.orders.helpers import create_order, user_id_of

LIST_URL = "/orders/"


def detail_url(order_id: int | str) -> str:
    return f"/orders/{order_id}/"


def cancel_url(order_id: int | str) -> str:
    return f"/orders/{order_id}/cancel/"


async def status_of(db: AsyncSession, order_id: int) -> OrderStatus:
    return await db.scalar(select(Order.status).where(Order.id == order_id))


# ---- history ----


async def test_empty_history(client: AsyncClient, db_session: AsyncSession) -> None:
    headers = await auth(client, db_session)

    response = await client.get(LIST_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "page": 1,
        "per_page": 10,
        "total_items": 0,
        "total_pages": 0,
    }


async def test_history_shows_orders_newest_first_with_details(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    user_id = await user_id_of(db_session)
    first = await create_order(db_session, user_id, [movies["Inception"]])
    second = await create_order(
        db_session, user_id, [movies["Titanic"], movies["Avatar"]], OrderStatus.PAID
    )

    body = (await client.get(LIST_URL, headers=headers)).json()

    assert [order["id"] for order in body["items"]] == [second.id, first.id]
    newest = body["items"][0]
    assert newest["status"] == "paid"
    assert newest["total_amount"] == "18.48"
    assert newest["created_at"]
    assert [item["name"] for item in newest["items"]] == ["Titanic", "Avatar"]
    assert [item["price_at_order"] for item in newest["items"]] == ["6.99", "11.49"]


async def test_history_contains_only_own_orders(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    mine = await auth(client, db_session, "me@example.com")
    await auth(client, db_session, "other@example.com")
    await create_order(db_session, await user_id_of(db_session, "me@example.com"), [movies["Inception"]])
    await create_order(db_session, await user_id_of(db_session, "other@example.com"), [movies["Titanic"]])

    body = (await client.get(LIST_URL, headers=mine)).json()

    assert body["total_items"] == 1
    assert body["items"][0]["items"][0]["name"] == "Inception"


async def test_history_filter_by_status(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    user_id = await user_id_of(db_session)
    await create_order(db_session, user_id, [movies["Inception"]], OrderStatus.PENDING)
    paid = await create_order(db_session, user_id, [movies["Titanic"]], OrderStatus.PAID)
    await create_order(db_session, user_id, [movies["Avatar"]], OrderStatus.CANCELED)

    body = (await client.get(LIST_URL, params={"status": "paid"}, headers=headers)).json()

    assert [order["id"] for order in body["items"]] == [paid.id]
    assert body["total_items"] == 1


async def test_history_pagination(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    user_id = await user_id_of(db_session)
    for title in ("Inception", "Titanic", "Avatar"):
        await create_order(db_session, user_id, [movies[title]])

    body = (
        await client.get(LIST_URL, params={"per_page": 2, "page": 2}, headers=headers)
    ).json()

    assert body["total_items"] == 3
    assert body["total_pages"] == 2
    assert len(body["items"]) == 1


async def test_history_invalid_parameters_return_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    for params in ({"page": 0}, {"per_page": 21}, {"status": "refunded"}):
        response = await client.get(LIST_URL, params=params, headers=headers)
        assert response.status_code == 422, params


async def test_history_requires_authentication(client: AsyncClient) -> None:
    assert (await client.get(LIST_URL)).status_code == 401


# ---- details ----


async def test_owner_sees_order_details(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    order = await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"], movies["Titanic"]]
    )

    response = await client.get(detail_url(order.id), headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == order.id
    assert body["status"] == "pending"
    assert body["total_amount"] == "16.98"
    assert [item["name"] for item in body["items"]] == ["Inception", "Titanic"]


async def test_details_of_another_users_order_return_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    other = await auth(client, db_session, "other@example.com")
    await auth(client, db_session, "owner@example.com")
    order = await create_order(
        db_session, await user_id_of(db_session, "owner@example.com"), [movies["Inception"]]
    )

    assert (await client.get(detail_url(order.id), headers=other)).status_code == 404


async def test_unknown_order_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    assert (await client.get(detail_url(9999), headers=headers)).status_code == 404


async def test_invalid_order_id_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    for order_id in ("0", "abc", "99999999999"):
        assert (await client.get(detail_url(order_id), headers=headers)).status_code == 422
        assert (await client.post(cancel_url(order_id), headers=headers)).status_code == 422


async def test_details_require_authentication(client: AsyncClient) -> None:
    assert (await client.get(detail_url(1))).status_code == 401


# ---- cancel ----


async def test_pending_order_can_be_canceled(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    order = await create_order(db_session, await user_id_of(db_session), [movies["Inception"]])

    response = await client.post(cancel_url(order.id), headers=headers)

    assert response.status_code == 200
    assert response.json()["status"] == "canceled"
    assert await status_of(db_session, order.id) == OrderStatus.CANCELED


async def test_movies_can_be_ordered_again_after_cancelation(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    created = (await client.post(LIST_URL, headers=headers)).json()
    await client.post(cancel_url(created["id"]), headers=headers)

    response = await client.post(LIST_URL, headers=headers)

    assert response.status_code == 201


async def test_paid_order_cannot_be_canceled(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    order = await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"]], OrderStatus.PAID
    )

    response = await client.post(cancel_url(order.id), headers=headers)

    assert response.status_code == 400
    assert "refund" in response.json()["detail"]
    assert await status_of(db_session, order.id) == OrderStatus.PAID


async def test_canceling_twice_returns_400(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    order = await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"]], OrderStatus.CANCELED
    )

    response = await client.post(cancel_url(order.id), headers=headers)

    assert response.status_code == 400
    assert "already canceled" in response.json()["detail"]


async def test_cannot_cancel_another_users_order(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    other = await auth(client, db_session, "other@example.com")
    await auth(client, db_session, "owner@example.com")
    order = await create_order(
        db_session, await user_id_of(db_session, "owner@example.com"), [movies["Inception"]]
    )

    response = await client.post(cancel_url(order.id), headers=other)

    assert response.status_code == 404
    assert await status_of(db_session, order.id) == OrderStatus.PENDING


async def test_canceling_an_unknown_order_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    assert (await client.post(cancel_url(9999), headers=headers)).status_code == 404


async def test_canceling_requires_authentication(client: AsyncClient) -> None:
    assert (await client.post(cancel_url(1))).status_code == 401
