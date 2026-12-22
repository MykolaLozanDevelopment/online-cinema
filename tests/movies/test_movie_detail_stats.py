from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth


async def detail(client: AsyncClient, movie_id: int) -> dict:
    response = await client.get(f"/movies/{movie_id}/")
    assert response.status_code == 200
    return response.json()


async def test_movie_without_activity_has_zero_counters(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)

    body = await detail(client, movies["Inception"].id)

    assert body["likes_count"] == 0
    assert body["dislikes_count"] == 0
    assert body["average_rating"] is None
    assert body["ratings_count"] == 0


async def test_detail_shows_likes_dislikes_and_average_rating(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    movie_id = movies["Inception"].id
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    third = await auth(client, db_session, "third@example.com")

    await client.put(
        f"/movies/{movie_id}/reaction/", json={"reaction": "like"}, headers=first
    )
    await client.put(
        f"/movies/{movie_id}/reaction/", json={"reaction": "like"}, headers=second
    )
    await client.put(
        f"/movies/{movie_id}/reaction/", json={"reaction": "dislike"}, headers=third
    )
    await client.put(f"/movies/{movie_id}/rating/", json={"rating": 8}, headers=first)
    await client.put(f"/movies/{movie_id}/rating/", json={"rating": 5}, headers=second)

    body = await detail(client, movie_id)

    assert body["likes_count"] == 2
    assert body["dislikes_count"] == 1
    assert body["average_rating"] == 6.5
    assert body["ratings_count"] == 2


async def test_detail_reflects_removed_reaction_and_rating(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    movie_id = movies["Inception"].id
    headers = await auth(client, db_session)
    await client.put(
        f"/movies/{movie_id}/reaction/", json={"reaction": "like"}, headers=headers
    )
    await client.put(f"/movies/{movie_id}/rating/", json={"rating": 9}, headers=headers)

    await client.delete(f"/movies/{movie_id}/reaction/", headers=headers)
    await client.delete(f"/movies/{movie_id}/rating/", headers=headers)

    body = await detail(client, movie_id)
    assert body["likes_count"] == 0
    assert body["average_rating"] is None
    assert body["ratings_count"] == 0


async def test_counters_do_not_mix_between_movies(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await client.put(
        f"/movies/{movies['Inception'].id}/reaction/",
        json={"reaction": "like"},
        headers=headers,
    )

    body = await detail(client, movies["Titanic"].id)

    assert body["likes_count"] == 0
