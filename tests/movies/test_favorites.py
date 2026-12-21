from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import UserGroupEnum
from src.movies.models import Favorite
from tests.accounts.helpers import bearer, create_user_in_group, login_as
from tests.movies.helpers import create_sample_movies


def url(movie_id: int) -> str:
    return f"/movies/{movie_id}/favorite/"


async def auth(
    client: AsyncClient, db: AsyncSession, email: str = "user@example.com"
) -> dict[str, str]:
    await create_user_in_group(db, UserGroupEnum.USER, email)
    return bearer(await login_as(client, email))


async def favorites_count(db: AsyncSession) -> int:
    return await db.scalar(select(func.count()).select_from(Favorite))


async def test_add_to_favorites(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await client.put(url(movies["Inception"].id), headers=headers)

    assert response.status_code == 200
    assert await favorites_count(db_session) == 1


async def test_adding_twice_keeps_a_single_record(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    for _ in range(2):
        response = await client.put(url(movies["Inception"].id), headers=headers)
        assert response.status_code == 200

    assert await favorites_count(db_session) == 1


async def test_remove_from_favorites(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await client.put(url(movies["Inception"].id), headers=headers)

    response = await client.delete(url(movies["Inception"].id), headers=headers)

    assert response.status_code == 200
    assert await favorites_count(db_session) == 0


async def test_removing_a_movie_that_is_not_in_favorites_succeeds(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await client.delete(url(movies["Inception"].id), headers=headers)

    assert response.status_code == 200


async def test_only_the_given_movie_is_removed(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await client.put(url(movies["Inception"].id), headers=headers)
    await client.put(url(movies["Titanic"].id), headers=headers)

    await client.delete(url(movies["Inception"].id), headers=headers)

    remaining = await db_session.scalars(select(Favorite.movie_id))
    assert list(remaining) == [movies["Titanic"].id]


async def test_favorites_of_different_users_are_independent(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    movie_id = movies["Inception"].id
    await client.put(url(movie_id), headers=first)
    await client.put(url(movie_id), headers=second)
    assert await favorites_count(db_session) == 2

    await client.delete(url(movie_id), headers=second)

    assert await favorites_count(db_session) == 1


async def test_unknown_movie_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    assert (await client.put(url(9999), headers=headers)).status_code == 404
    assert (await client.delete(url(9999), headers=headers)).status_code == 404


async def test_invalid_movie_id_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    for movie_id in ("0", "abc", "99999999999"):
        response = await client.put(f"/movies/{movie_id}/favorite/", headers=headers)
        assert response.status_code == 422, movie_id


async def test_requests_without_token_return_401(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)

    assert (await client.put(url(movies["Inception"].id))).status_code == 401
    assert (await client.delete(url(movies["Inception"].id))).status_code == 401
    assert await favorites_count(db_session) == 0
