from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.cart.models import Cart, CartItem
from tests.cart.test_cart import CART_URL, add, count
from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth


def item_url(movie_id: int) -> str:
    return f"/cart/items/{movie_id}/"


async def test_remove_movie_returns_updated_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await add(client, headers, movies["Titanic"].id)

    response = await client.delete(item_url(movies["Inception"].id), headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert [item["name"] for item in body["items"]] == ["Titanic"]
    assert body["total_items"] == 1
    assert body["total_price"] == "6.99"


async def test_removed_movie_can_be_added_again(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await client.delete(item_url(movies["Inception"].id), headers=headers)

    response = await add(client, headers, movies["Inception"].id)

    assert response.status_code == 201


async def test_removing_a_movie_that_is_not_in_the_cart_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)

    response = await client.delete(item_url(movies["Titanic"].id), headers=headers)

    assert response.status_code == 404


async def test_removing_without_a_cart_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await client.delete(item_url(movies["Inception"].id), headers=headers)

    assert response.status_code == 404


async def test_user_cannot_remove_movies_from_another_users_cart(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    owner = await auth(client, db_session, "owner@example.com")
    other = await auth(client, db_session, "other@example.com")
    await add(client, owner, movies["Inception"].id)

    response = await client.delete(item_url(movies["Inception"].id), headers=other)

    assert response.status_code == 404
    assert await count(db_session, CartItem) == 1


async def test_invalid_movie_id_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    for movie_id in ("0", "abc", "99999999999"):
        response = await client.delete(item_url(movie_id), headers=headers)
        assert response.status_code == 422, movie_id


async def test_removing_requires_authentication(client: AsyncClient) -> None:
    assert (await client.delete(item_url(1))).status_code == 401


# ---- clear ----


async def test_clear_cart_removes_all_movies(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add(client, headers, movies["Inception"].id)
    await add(client, headers, movies["Titanic"].id)

    response = await client.delete(CART_URL, headers=headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "total_items": 0, "total_price": "0.00"}
    assert await count(db_session, CartItem) == 0
    assert await count(db_session, Cart) == 1


async def test_clearing_an_empty_or_missing_cart_succeeds(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    first = await client.delete(CART_URL, headers=headers)
    second = await client.delete(CART_URL, headers=headers)

    assert first.status_code == second.status_code == 200


async def test_clearing_does_not_touch_other_carts(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    await add(client, first, movies["Inception"].id)
    await add(client, second, movies["Inception"].id)

    await client.delete(CART_URL, headers=first)

    assert (await client.get(CART_URL, headers=second)).json()["total_items"] == 1


async def test_clearing_requires_authentication(client: AsyncClient) -> None:
    assert (await client.delete(CART_URL)).status_code == 401
