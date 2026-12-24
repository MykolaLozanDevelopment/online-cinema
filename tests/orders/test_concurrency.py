import asyncio

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import UserGroupEnum
from src.orders.models import Order, OrderItem, OrderStatus
from tests.accounts.helpers import bearer, create_user_in_group, login_as
from tests.movies.helpers import create_sample_movies
from tests.orders.helpers import create_order

PARALLEL_REQUESTS = 5


async def login(
    client: AsyncClient,
    db: AsyncSession,
    email: str,
    group: UserGroupEnum = UserGroupEnum.USER,
):
    """Create a user and log in; return the user and the authorization headers."""
    user = await create_user_in_group(db, group, email)
    return user, bearer(await login_as(client, email))


async def count(db: AsyncSession, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


async def status_of(db: AsyncSession, order_id: int) -> OrderStatus:
    return await db.scalar(select(Order.status).where(Order.id == order_id))


# ---- placing orders ----


async def test_parallel_order_requests_create_a_single_order(
    concurrent_client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    _, headers = await login(concurrent_client, db_session, "user@example.com")
    for title in ("Inception", "Titanic"):
        await concurrent_client.post(
            "/cart/items/", json={"movie_id": movies[title].id}, headers=headers
        )

    responses = await asyncio.gather(
        *(
            concurrent_client.post("/orders/", headers=headers)
            for _ in range(PARALLEL_REQUESTS)
        )
    )

    codes = sorted(response.status_code for response in responses)
    assert codes == [201] + [409] * (PARALLEL_REQUESTS - 1)
    assert await count(db_session, Order) == 1
    assert await count(db_session, OrderItem) == 2


async def test_parallel_order_requests_of_different_users_do_not_block_each_other(
    concurrent_client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = (await login(concurrent_client, db_session, "first@example.com"))[1]
    second = (await login(concurrent_client, db_session, "second@example.com"))[1]
    for headers in (first, second):
        await concurrent_client.post(
            "/cart/items/", json={"movie_id": movies["Inception"].id}, headers=headers
        )

    responses = await asyncio.gather(
        concurrent_client.post("/orders/", headers=first),
        concurrent_client.post("/orders/", headers=second),
    )

    assert [response.status_code for response in responses] == [201, 201]
    assert await count(db_session, Order) == 2


# ---- paying and canceling ----


async def test_parallel_payments_of_one_order_succeed_once(
    concurrent_client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer, _ = await login(concurrent_client, db_session, "customer@example.com")
    _, admin = await login(
        concurrent_client, db_session, "admin@example.com", UserGroupEnum.ADMIN
    )
    order = await create_order(db_session, customer.id, [movies["Inception"]])

    responses = await asyncio.gather(
        *(
            concurrent_client.post(f"/admin/orders/{order.id}/pay/", headers=admin)
            for _ in range(PARALLEL_REQUESTS)
        )
    )

    codes = sorted(response.status_code for response in responses)
    assert codes == [200] + [400] * (PARALLEL_REQUESTS - 1)
    assert await status_of(db_session, order.id) == OrderStatus.PAID


async def test_parallel_cancelations_of_one_order_succeed_once(
    concurrent_client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer, headers = await login(concurrent_client, db_session, "customer@example.com")
    order = await create_order(db_session, customer.id, [movies["Inception"]])

    responses = await asyncio.gather(
        *(
            concurrent_client.post(f"/orders/{order.id}/cancel/", headers=headers)
            for _ in range(PARALLEL_REQUESTS)
        )
    )

    codes = sorted(response.status_code for response in responses)
    assert codes == [200] + [400] * (PARALLEL_REQUESTS - 1)
    assert await status_of(db_session, order.id) == OrderStatus.CANCELED


async def test_cancel_and_pay_at_the_same_moment_only_one_succeeds(
    concurrent_client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer, customer_headers = await login(
        concurrent_client, db_session, "customer@example.com"
    )
    _, admin = await login(
        concurrent_client, db_session, "admin@example.com", UserGroupEnum.ADMIN
    )
    order = await create_order(db_session, customer.id, [movies["Inception"]])

    cancel_response, pay_response = await asyncio.gather(
        concurrent_client.post(f"/orders/{order.id}/cancel/", headers=customer_headers),
        concurrent_client.post(f"/admin/orders/{order.id}/pay/", headers=admin),
    )

    assert sorted([cancel_response.status_code, pay_response.status_code]) == [200, 400]
    winner = OrderStatus.CANCELED if cancel_response.status_code == 200 else OrderStatus.PAID
    assert await status_of(db_session, order.id) == winner
