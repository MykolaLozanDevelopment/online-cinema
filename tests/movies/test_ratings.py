from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth


def url(movie_id: int) -> str:
    return f"/movies/{movie_id}/rating/"


async def rate(client: AsyncClient, headers: dict, movie_id: int, rating):
    return await client.put(url(movie_id), json={"rating": rating}, headers=headers)


async def test_rate_a_movie(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await rate(client, headers, movies["Inception"].id, 7)

    assert response.status_code == 200
    assert response.json() == {"average_rating": 7.0, "ratings_count": 1, "my_rating": 7}


async def test_new_rating_replaces_the_previous_one(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    movie_id = movies["Inception"].id
    await rate(client, headers, movie_id, 3)

    response = await rate(client, headers, movie_id, 9)

    assert response.json() == {"average_rating": 9.0, "ratings_count": 1, "my_rating": 9}


async def test_repeating_the_same_rating_changes_nothing(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    movie_id = movies["Inception"].id

    for _ in range(2):
        response = await rate(client, headers, movie_id, 6)

    assert response.json()["ratings_count"] == 1


async def test_average_of_several_users(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    movie_id = movies["Inception"].id
    await rate(client, first, movie_id, 8)

    response = await rate(client, second, movie_id, 5)

    assert response.json() == {"average_rating": 6.5, "ratings_count": 2, "my_rating": 5}


async def test_average_is_rounded_to_one_decimal(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    movie_id = movies["Inception"].id
    for index, rating in enumerate([7, 8, 8]):
        headers = await auth(client, db_session, f"user{index}@example.com")
        response = await rate(client, headers, movie_id, rating)

    assert response.json()["average_rating"] == 7.7


async def test_ratings_are_counted_per_movie(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await rate(client, headers, movies["Inception"].id, 10)

    response = await rate(client, headers, movies["Titanic"].id, 4)

    assert response.json() == {"average_rating": 4.0, "ratings_count": 1, "my_rating": 4}


async def test_boundary_ratings_are_accepted(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    for rating in (1, 10):
        response = await rate(client, headers, movies["Inception"].id, rating)
        assert response.status_code == 200


async def test_invalid_ratings_return_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    for rating in (0, 11, -1, 7.5, "abc", None):
        response = await rate(client, headers, movies["Inception"].id, rating)
        assert response.status_code == 422, rating

    empty = await client.put(url(movies["Inception"].id), json={}, headers=headers)
    assert empty.status_code == 422


async def test_remove_rating(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    movie_id = movies["Inception"].id
    await rate(client, headers, movie_id, 7)

    response = await client.delete(url(movie_id), headers=headers)

    assert response.status_code == 200
    assert response.json() == {
        "average_rating": None,
        "ratings_count": 0,
        "my_rating": None,
    }


async def test_removing_my_rating_keeps_the_others(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    movie_id = movies["Inception"].id
    await rate(client, first, movie_id, 8)
    await rate(client, second, movie_id, 4)

    response = await client.delete(url(movie_id), headers=second)

    assert response.json() == {"average_rating": 8.0, "ratings_count": 1, "my_rating": None}


async def test_removing_a_missing_rating_succeeds(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await client.delete(url(movies["Inception"].id), headers=headers)

    assert response.status_code == 200


async def test_unknown_movie_returns_404(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    assert (await rate(client, headers, 9999, 5)).status_code == 404
    assert (await client.delete(url(9999), headers=headers)).status_code == 404


async def test_requests_without_token_return_401(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    movie_id = movies["Inception"].id

    assert (await client.put(url(movie_id), json={"rating": 5})).status_code == 401
    assert (await client.delete(url(movie_id))).status_code == 401
