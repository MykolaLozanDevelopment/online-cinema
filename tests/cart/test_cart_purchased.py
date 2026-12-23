from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import UserGroupEnum
from src.cart.models import Cart
from src.orders.models import OrderStatus
from tests.cart.test_cart import CART_URL, add, count
from tests.cart.test_cart_admin import staff
from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth
from tests.orders.helpers import create_order, user_id_of


async def test_purchased_movie_cannot_be_added(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"]], OrderStatus.PAID
    )

    response = await add(client, headers, movies["Inception"].id)

    assert response.status_code == 409
    assert "purchased" in response.json()["detail"]


async def test_rejected_purchase_does_not_create_a_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"]], OrderStatus.PAID
    )

    await add(client, headers, movies["Inception"].id)

    assert await count(db_session, Cart) == 0


async def test_other_movies_can_still_be_added(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await create_order(
        db_session, await user_id_of(db_session), [movies["Inception"]], OrderStatus.PAID
    )

    assert (await add(client, headers, movies["Titanic"].id)).status_code == 201


async def test_movie_from_a_pending_order_can_be_added(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await create_order(db_session, await user_id_of(db_session), [movies["Inception"]])

    assert (await add(client, headers, movies["Inception"].id)).status_code == 201


async def test_movie_from_a_canceled_order_can_be_added(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await create_order(
        db_session,
        await user_id_of(db_session),
        [movies["Inception"]],
        OrderStatus.CANCELED,
    )

    assert (await add(client, headers, movies["Inception"].id)).status_code == 201


async def test_purchase_of_another_user_does_not_block_adding(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    await auth(client, db_session, "buyer@example.com")
    other = await auth(client, db_session, "other@example.com")
    await create_order(
        db_session,
        await user_id_of(db_session, "buyer@example.com"),
        [movies["Inception"]],
        OrderStatus.PAID,
    )

    assert (await add(client, other, movies["Inception"].id)).status_code == 201


async def test_full_flow_after_payment_the_movie_cannot_be_added_again(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer = await auth(client, db_session, "customer@example.com")
    admin = await staff(client, db_session, UserGroupEnum.ADMIN)
    await add(client, customer, movies["Inception"].id)
    order = (await client.post("/orders/", headers=customer)).json()
    await client.post(f"/admin/orders/{order['id']}/pay/", headers=admin)

    cart = (await client.get(CART_URL, headers=customer)).json()
    response = await add(client, customer, movies["Inception"].id)

    assert cart["total_items"] == 0
    assert response.status_code == 409
