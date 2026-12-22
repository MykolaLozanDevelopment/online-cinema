from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.cart.models import Cart, CartItem
from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth

CART_URL = "/cart/"
ITEMS_URL = "/cart/items/"


async def add(client: AsyncClient, headers: dict, movie_id: int):
    return await client.post(ITEMS_URL, json={"movie_id": movie_id}, headers=headers)


async def count(db: AsyncSession, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


# ---- view ----


async def test_empty_cart(client: AsyncClient, db_session: AsyncSession) -> None:
    headers = await auth(client, db_session)

    response = await client.get(CART_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total_items": 0, "total_price": "0.00"}


async def test_viewing_does_not_create_a_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    await client.get(CART_URL, headers=headers)

    assert await count(db_session, Cart) == 0


async def test_cart_requires_authentication(client: AsyncClient) -> None:
    assert (await client.get(CART_URL)).status_code == 401


async def test_carts_are_personal(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    await add(client, first, movies["Inception"].id)

    response = await client.get(CART_URL, headers=second)

    assert response.json()["items"] == []


# ---- add ----


async def test_add_movie_returns_the_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await add(client, headers, movies["Inception"].id)

    assert response.status_code == 201
    body = response.json()
    assert body["total_items"] == 1
    assert body["total_price"] == "9.99"
    item = body["items"][0]
    assert item["movie_id"] == movies["Inception"].id
    assert item["name"] == "Inception"
    assert item["year"] == 2010
    assert item["price"] == "9.99"
    assert [genre["name"] for genre in item["genres"]] == ["Sci-Fi", "Thriller"]
    assert item["added_at"]


async def test_cart_keeps_the_order_of_addition_and_sums_prices(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Titanic"].id)
    await add(client, headers, movies["Inception"].id)

    body = (await client.get(CART_URL, headers=headers)).json()

    assert [item["name"] for item in body["items"]] == ["Titanic", "Inception"]
    assert body["total_items"] == 2
    assert body["total_price"] == "16.98"


async def test_one_cart_is_created_per_user(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    await add(client, headers, movies["Inception"].id)
    await add(client, headers, movies["Titanic"].id)

    assert await count(db_session, Cart) == 1
    assert await count(db_session, CartItem) == 2


async def test_adding_the_same_movie_twice_returns_409(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)

    response = await add(client, headers, movies["Inception"].id)

    assert response.status_code == 409
    assert await count(db_session, CartItem) == 1


async def test_different_users_can_add_the_same_movie(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")

    assert (await add(client, first, movies["Inception"].id)).status_code == 201
    assert (await add(client, second, movies["Inception"].id)).status_code == 201


async def test_unknown_movie_returns_404_and_creates_no_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    response = await add(client, headers, 9999)

    assert response.status_code == 404
    assert await count(db_session, Cart) == 0


async def test_invalid_movie_id_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    for body in ({"movie_id": 0}, {"movie_id": -1}, {"movie_id": "abc"},
                 {"movie_id": 99999999999}, {}):
        response = await client.post(ITEMS_URL, json=body, headers=headers)
        assert response.status_code == 422, body


async def test_adding_requires_authentication(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)

    response = await client.post(ITEMS_URL, json={"movie_id": movies["Inception"].id})

    assert response.status_code == 401
    assert await count(db_session, Cart) == 0
