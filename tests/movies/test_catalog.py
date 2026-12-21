from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.movies.helpers import create_sample_movies

URL = "/movies/"


def names(response) -> list[str]:
    return [item["name"] for item in response.json()["items"]]


# ---- basics and pagination ----


async def test_empty_catalog(client: AsyncClient) -> None:
    response = await client.get(URL)

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "page": 1,
        "per_page": 10,
        "total_items": 0,
        "total_pages": 0,
    }


async def test_catalog_returns_all_movies_newest_first(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL)

    body = response.json()
    assert body["total_items"] == 5
    assert body["total_pages"] == 1
    assert names(response) == [
        "Avatar",
        "Titanic",
        "The Godfather",
        "Interstellar",
        "Inception",
    ]


async def test_movie_item_fields(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"search": "inception"})

    item = response.json()["items"][0]
    assert item["year"] == 2010
    assert item["time"] == 148
    assert item["imdb"] == 8.8
    assert item["votes"] == 2_300_000
    assert item["price"] == "9.99"
    assert item["uuid"]
    assert {genre["name"] for genre in item["genres"]} == {"Sci-Fi", "Thriller"}


async def test_pagination_splits_results(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    first = await client.get(URL, params={"per_page": 2, "page": 1})
    third = await client.get(URL, params={"per_page": 2, "page": 3})

    assert first.json()["total_pages"] == 3
    assert first.json()["total_items"] == 5
    assert len(names(first)) == 2
    assert names(third) == ["Inception"]


async def test_page_beyond_last_is_empty(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"page": 9})

    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.json()["total_items"] == 5


async def test_pages_do_not_overlap(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    seen: list[str] = []
    for page in (1, 2, 3):
        response = await client.get(
            URL, params={"per_page": 2, "page": page, "sort_by": "imdb"}
        )
        seen += names(response)

    assert len(seen) == len(set(seen)) == 5


async def test_invalid_pagination_returns_422(client: AsyncClient) -> None:
    for params in ({"page": 0}, {"per_page": 0}, {"per_page": 21}):
        assert (await client.get(URL, params=params)).status_code == 422


# ---- search ----


async def test_search_by_title_is_case_insensitive(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"search": "INCEP"})

    assert names(response) == ["Inception"]


async def test_search_by_description(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"search": "wormhole"})

    assert names(response) == ["Interstellar"]


async def test_search_by_actor(client: AsyncClient, db_session: AsyncSession) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"search": "dicaprio"})

    assert set(names(response)) == {"Inception", "Titanic"}


async def test_search_by_director(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"search": "cameron"})

    assert set(names(response)) == {"Titanic", "Avatar"}


async def test_search_does_not_return_duplicates(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"search": "a"})

    found = names(response)
    assert len(found) == len(set(found))
    assert response.json()["total_items"] == len(found)


async def test_search_treats_wildcards_literally(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    for term in ("%", "_"):
        response = await client.get(URL, params={"search": term})
        assert response.json()["total_items"] == 0


async def test_search_without_matches_returns_empty_page(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"search": "zzzz"})

    assert response.json()["items"] == []
    assert response.json()["total_pages"] == 0


async def test_empty_search_returns_422(client: AsyncClient) -> None:
    assert (await client.get(URL, params={"search": ""})).status_code == 422


# ---- filters ----


async def test_filter_by_year(client: AsyncClient, db_session: AsyncSession) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"year": 2010})

    assert names(response) == ["Inception"]


async def test_filter_by_min_imdb(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"min_imdb": 8.5})

    assert set(names(response)) == {"Inception", "Interstellar", "The Godfather"}


async def test_filter_by_max_imdb(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"max_imdb": 8.0})

    assert set(names(response)) == {"Titanic", "Avatar"}


async def test_filter_by_imdb_range(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"min_imdb": 8.0, "max_imdb": 8.8})

    assert set(names(response)) == {"Inception", "Interstellar"}


async def test_filter_by_genre(client: AsyncClient, db_session: AsyncSession) -> None:
    _, genres = await create_sample_movies(db_session)

    response = await client.get(URL, params={"genre_id": genres["Drama"].id})

    assert set(names(response)) == {"Interstellar", "The Godfather", "Titanic"}


async def test_filters_can_be_combined(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    _, genres = await create_sample_movies(db_session)

    response = await client.get(
        URL, params={"genre_id": genres["Sci-Fi"].id, "min_imdb": 8.7}
    )

    assert set(names(response)) == {"Inception", "Interstellar"}


async def test_filter_with_unknown_genre_returns_empty_page(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"genre_id": 9999})

    assert response.json()["items"] == []


async def test_invalid_filter_values_return_422(client: AsyncClient) -> None:
    for params in ({"min_imdb": 11}, {"max_imdb": -1}, {"genre_id": 0}, {"year": 100}):
        assert (await client.get(URL, params=params)).status_code == 422


# ---- sorting ----


async def test_sort_by_year_ascending(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"sort_by": "year", "order": "asc"})

    assert names(response) == [
        "The Godfather",
        "Titanic",
        "Avatar",
        "Inception",
        "Interstellar",
    ]


async def test_sort_by_price_ascending(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"sort_by": "price", "order": "asc"})

    assert names(response) == [
        "Titanic",
        "The Godfather",
        "Inception",
        "Avatar",
        "Interstellar",
    ]


async def test_sort_by_imdb_descending_is_the_default_order(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"sort_by": "imdb"})

    assert names(response)[:3] == ["The Godfather", "Inception", "Interstellar"]


async def test_ties_are_ordered_by_id(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"sort_by": "imdb"})

    assert names(response)[3:] == ["Titanic", "Avatar"]


async def test_sort_by_votes_as_popularity(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"sort_by": "votes"})

    assert names(response)[0] == "Inception"


async def test_sort_by_name_ascending(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(URL, params={"sort_by": "name", "order": "asc"})

    assert names(response) == [
        "Avatar",
        "Inception",
        "Interstellar",
        "The Godfather",
        "Titanic",
    ]


async def test_sorting_works_together_with_filters_and_pagination(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get(
        URL,
        params={
            "min_imdb": 8.0,
            "sort_by": "price",
            "order": "desc",
            "per_page": 2,
            "page": 1,
        },
    )

    assert names(response) == ["Interstellar", "Inception"]
    assert response.json()["total_items"] == 3


async def test_invalid_sort_field_returns_422(client: AsyncClient) -> None:
    assert (await client.get(URL, params={"sort_by": "color"})).status_code == 422
    assert (await client.get(URL, params={"order": "sideways"})).status_code == 422
