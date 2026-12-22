from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.movies.helpers import create_sample_movies
from tests.movies.test_favorites import auth, url

LIST_URL = "/movies/favorites/"


def names(response) -> list[str]:
    return [item["name"] for item in response.json()["items"]]


async def add_favorites(
    client: AsyncClient, headers: dict, movies: dict, titles: list[str]
) -> None:
    for title in titles:
        await client.put(url(movies[title].id), headers=headers)


async def test_requires_authentication(client: AsyncClient) -> None:
    assert (await client.get(LIST_URL)).status_code == 401


async def test_empty_list_when_nothing_is_favorite(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)
    headers = await auth(client, db_session)

    response = await client.get(LIST_URL, headers=headers)

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total_items"] == 0


async def test_recently_added_favorites_come_first(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add_favorites(client, headers, movies, ["Titanic", "Inception", "Avatar"])

    response = await client.get(LIST_URL, headers=headers)

    assert names(response) == ["Avatar", "Inception", "Titanic"]


async def test_only_own_favorites_are_listed(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    first = await auth(client, db_session, "first@example.com")
    second = await auth(client, db_session, "second@example.com")
    await add_favorites(client, first, movies, ["Inception"])
    await add_favorites(client, second, movies, ["Titanic", "Avatar"])

    response = await client.get(LIST_URL, headers=first)

    assert names(response) == ["Inception"]
    assert response.json()["total_items"] == 1


async def test_removed_favorite_disappears_from_the_list(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add_favorites(client, headers, movies, ["Inception", "Titanic"])
    await client.delete(url(movies["Titanic"].id), headers=headers)

    response = await client.get(LIST_URL, headers=headers)

    assert names(response) == ["Inception"]


async def test_search_works_inside_favorites(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add_favorites(client, headers, movies, ["Inception", "Titanic", "Avatar"])

    response = await client.get(LIST_URL, params={"search": "cameron"}, headers=headers)

    assert set(names(response)) == {"Titanic", "Avatar"}


async def test_search_does_not_leak_movies_outside_favorites(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add_favorites(client, headers, movies, ["Inception"])

    response = await client.get(LIST_URL, params={"search": "cameron"}, headers=headers)

    assert response.json()["items"] == []


async def test_filters_work_inside_favorites(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, genres = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add_favorites(client, headers, movies, ["Inception", "Titanic", "Avatar"])

    by_rating = await client.get(LIST_URL, params={"min_imdb": 8.0}, headers=headers)
    by_year = await client.get(LIST_URL, params={"year": 1997}, headers=headers)
    by_genre = await client.get(
        LIST_URL, params={"genre_id": genres["Sci-Fi"].id}, headers=headers
    )

    assert names(by_rating) == ["Inception"]
    assert names(by_year) == ["Titanic"]
    assert set(names(by_genre)) == {"Inception", "Avatar"}


async def test_sorting_works_inside_favorites(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add_favorites(client, headers, movies, ["Inception", "Titanic", "Avatar"])

    response = await client.get(
        LIST_URL, params={"sort_by": "year", "order": "asc"}, headers=headers
    )

    assert names(response) == ["Titanic", "Avatar", "Inception"]


async def test_pagination_counts_only_favorites(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)
    headers = await auth(client, db_session)
    await add_favorites(client, headers, movies, ["Inception", "Titanic", "Avatar"])

    response = await client.get(
        LIST_URL, params={"per_page": 2, "page": 2}, headers=headers
    )

    body = response.json()
    assert body["total_items"] == 3
    assert body["total_pages"] == 2
    assert len(body["items"]) == 1


async def test_invalid_parameters_return_422(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    headers = await auth(client, db_session)

    for params in ({"per_page": 50}, {"sort_by": "color"}, {"min_imdb": 11}):
        response = await client.get(LIST_URL, params=params, headers=headers)
        assert response.status_code == 422
