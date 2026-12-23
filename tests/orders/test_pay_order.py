from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import UserGroupEnum
from src.orders.models import Order, OrderStatus
from tests.cart.test_cart import CART_URL, add
from tests.cart.test_cart_admin import staff
from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth
from tests.orders.helpers import create_order, user_id_of


def pay_url(order_id: int | str) -> str:
    return f"/admin/orders/{order_id}/pay/"


async def status_of(db: AsyncSession, order_id: int) -> OrderStatus:
    return await db.scalar(select(Order.status).where(Order.id == order_id))


async def test_admin_marks_a_pending_order_as_paid(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer = await auth(client, db_session, "customer@example.com")
    order = await create_order(
        db_session, await user_id_of(db_session, "customer@example.com"), [movies["Inception"]]
    )
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)

    response = await client.post(pay_url(order.id), headers=admin)

    assert response.status_code == 200
    assert response.json()["status"] == "paid"
    assert await status_of(db_session, order.id) == OrderStatus.PAID
    history = (await client.get("/orders/", headers=customer)).json()
    assert history["items"][0]["status"] == "paid"


async def test_payment_removes_ordered_movies_from_the_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer = await auth(client, db_session, "customer@example.com")
    await add(client, customer, movies["Inception"].id)
    order = (await client.post("/orders/", headers=customer)).json()
    await add(client, customer, movies["Titanic"].id)
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)

    await client.post(pay_url(order["id"]), headers=admin)

    cart = (await client.get(CART_URL, headers=customer)).json()
    assert [item["name"] for item in cart["items"]] == ["Titanic"]


async def test_payment_does_not_touch_carts_of_other_users(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    buyer = await auth(client, db_session, "buyer@example.com")
    other = await auth(client, db_session, "other@example.com")
    await add(client, buyer, movies["Inception"].id)
    await add(client, other, movies["Inception"].id)
    order = (await client.post("/orders/", headers=buyer)).json()
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)

    await client.post(pay_url(order["id"]), headers=admin)

    assert (await client.get(CART_URL, headers=other)).json()["total_items"] == 1
    assert (await client.get(CART_URL, headers=buyer)).json()["total_items"] == 0


async def test_paid_order_cannot_be_paid_again(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    await auth(client, db_session, "customer@example.com")
    order = await create_order(
        db_session,
        await user_id_of(db_session, "customer@example.com"),
        [movies["Inception"]],
        OrderStatus.PAID,
    )
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)

    response = await client.post(pay_url(order.id), headers=admin)

    assert response.status_code == 400
    assert "already paid" in response.json()["detail"]


async def test_canceled_order_cannot_be_paid(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    await auth(client, db_session, "customer@example.com")
    order = await create_order(
        db_session,
        await user_id_of(db_session, "customer@example.com"),
        [movies["Inception"]],
        OrderStatus.CANCELED,
    )
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)

    response = await client.post(pay_url(order.id), headers=admin)

    assert response.status_code == 400
    assert await status_of(db_session, order.id) == OrderStatus.CANCELED


async def test_unknown_order_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)

    assert (await client.post(pay_url(9999), headers=admin)).status_code == 404


async def test_invalid_order_id_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)

    for order_id in ("0", "abc", "99999999999"):
        assert (await client.post(pay_url(order_id), headers=admin)).status_code == 422


async def test_moderator_cannot_mark_orders_as_paid(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    await auth(client, db_session, "customer@example.com")
    order = await create_order(
        db_session, await user_id_of(db_session, "customer@example.com"), [movies["Inception"]]
    )
    moderator = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.post(pay_url(order.id), headers=moderator)

    assert response.status_code == 403
    assert await status_of(db_session, order.id) == OrderStatus.PENDING


async def test_regular_user_cannot_mark_orders_as_paid(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer = await auth(client, db_session, "customer@example.com")
    order = await create_order(
        db_session, await user_id_of(db_session, "customer@example.com"), [movies["Inception"]]
    )

    response = await client.post(pay_url(order.id), headers=customer)

    assert response.status_code == 403
    assert await status_of(db_session, order.id) == OrderStatus.PENDING


async def test_paying_requires_authentication(client: AsyncClient) -> None:
    assert (await client.post(pay_url(1))).status_code == 401
