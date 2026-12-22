from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth


def url(movie_id: int) -> str:
    return f"/movies/{movie_id}/reaction/"


async def react(client: AsyncClient, headers: dict, movie_id: int, reaction: str):
    return await client.put(url(movie_id), json={"reaction": reaction}, headers=headers)


async def test_like_a_movie(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await react(client, headers, movies["Inception"].id, "like")

    assert response.status_code == 200
    assert response.json() == {"likes": 1, "dislikes": 0, "my_reaction": "like"}


async def test_dislike_a_movie(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await react(client, headers, movies["Inception"].id, "dislike")

    assert response.json() == {"likes": 0, "dislikes": 1, "my_reaction": "dislike"}


async def test_new_reaction_replaces_the_previous_one(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    movie_id = movies["Inception"].id
    await react(client, headers, movie_id, "like")

    response = await react(client, headers, movie_id, "dislike")

    assert response.json() == {"likes": 0, "dislikes": 1, "my_reaction": "dislike"}


async def test_repeating_the_same_reaction_changes_nothing(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    movie_id = movies["Inception"].id

    for _ in range(2):
        response = await react(client, headers, movie_id, "like")

    assert response.json() == {"likes": 1, "dislikes": 0, "my_reaction": "like"}


async def test_reactions_of_different_users_are_counted_together(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    third = await auth(client, db_session, "third@example.com")
    movie_id = movies["Inception"].id

    await react(client, first, movie_id, "like")
    await react(client, second, movie_id, "like")
    response = await react(client, third, movie_id, "dislike")

    assert response.json() == {"likes": 2, "dislikes": 1, "my_reaction": "dislike"}


async def test_my_reaction_is_personal(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    movie_id = movies["Inception"].id
    await react(client, first, movie_id, "like")

    response = await client.delete(url(movie_id), headers=second)

    assert response.json() == {"likes": 1, "dislikes": 0, "my_reaction": None}


async def test_reactions_are_counted_per_movie(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await react(client, headers, movies["Inception"].id, "like")

    response = await react(client, headers, movies["Titanic"].id, "dislike")

    assert response.json() == {"likes": 0, "dislikes": 1, "my_reaction": "dislike"}


async def test_remove_reaction(client: AsyncClient, db_session: AsyncSession) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    movie_id = movies["Inception"].id
    await react(client, headers, movie_id, "like")

    response = await client.delete(url(movie_id), headers=headers)

    assert response.status_code == 200
    assert response.json() == {"likes": 0, "dislikes": 0, "my_reaction": None}


async def test_removing_a_missing_reaction_succeeds(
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

    assert (await react(client, headers, 9999, "like")).status_code == 404
    assert (await client.delete(url(9999), headers=headers)).status_code == 404


async def test_unknown_reaction_returns_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    for body in ({"reaction": "love"}, {}, {"reaction": None}):
        response = await client.put(
            url(movies["Inception"].id), json=body, headers=headers
        )
        assert response.status_code == 422


async def test_requests_without_token_return_401(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    movie_id = movies["Inception"].id

    put = await client.put(url(movie_id), json={"reaction": "like"})
    delete = await client.delete(url(movie_id))

    assert put.status_code == 401
    assert delete.status_code == 401
