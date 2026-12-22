from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import User, UserGroupEnum
from src.cart.models import Cart
from tests.accounts.helpers import bearer, create_user_in_group, login_as
from tests.cart.test_cart import add, count
from tests.movies.helpers import create_sample_movies


def url(user_id: int | str) -> str:
    return f"/admin/users/{user_id}/cart/"


async def customer_with_items(
    client: AsyncClient, db: AsyncSession, movies: dict, titles: list[str]
) -> User:
    customer = await create_user_in_group(db, UserGroupEnum.USER, "customer@example.com")
    headers = bearer(await login_as(client, "customer@example.com"))
    for title in titles:
        await add(client, headers, movies[title].id)
    return customer


async def staff(
    client: AsyncClient, db: AsyncSession, group: UserGroupEnum
) -> dict[str, str]:
    email = f"{group.value.lower()}@example.com"
    await create_user_in_group(db, group, email)
    return bearer(await login_as(client, email))


async def test_moderator_sees_the_cart_of_a_user(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer = await customer_with_items(client, db_session, movies, ["Inception", "Titanic"])
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.get(url(customer.id), headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert [item["name"] for item in body["items"]] == ["Inception", "Titanic"]
    assert body["total_price"] == "16.98"


async def test_admin_sees_the_cart_of_a_user(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer = await customer_with_items(client, db_session, movies, ["Avatar"])
    headers = await staff(client, db_session, UserGroupEnum.ADMIN)

    response = await client.get(url(customer.id), headers=headers)

    assert response.status_code == 200
    assert response.json()["total_items"] == 1


async def test_regular_user_cannot_view_a_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    customer = await customer_with_items(client, db_session, movies, ["Inception"])
    headers = bearer(await login_as(client, "customer@example.com"))

    response = await client.get(url(customer.id), headers=headers)

    assert response.status_code == 403


async def test_viewing_without_token_returns_401(client: AsyncClient) -> None:
    assert (await client.get(url(1))).status_code == 401


async def test_unknown_user_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    assert (await client.get(url(9999), headers=headers)).status_code == 404


async def test_user_without_a_cart_gives_an_empty_list_and_no_cart_is_created(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    customer = await create_user_in_group(db_session, UserGroupEnum.USER, "customer@example.com")
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    response = await client.get(url(customer.id), headers=headers)

    assert response.json() == {"items": [], "total_items": 0, "total_price": "0.00"}
    assert await count(db_session, Cart) == 0


async def test_invalid_user_id_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await staff(client, db_session, UserGroupEnum.MODERATOR)

    for user_id in ("0", "abc", "99999999999"):
        response = await client.get(url(user_id), headers=headers)
        assert response.status_code == 422, user_id
