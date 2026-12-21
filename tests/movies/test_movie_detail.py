from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.movies.models import Genre
from tests.movies.helpers import create_sample_movies


# ---- movie details ----


async def test_movie_detail_returns_full_description(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)

    response = await client.get(f"/movies/{movies['Inception'].id}/")

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Inception"
    assert body["year"] == 2010
    assert body["time"] == 148
    assert body["imdb"] == 8.8
    assert body["votes"] == 2_300_000
    assert body["price"] == "9.99"
    assert body["description"] == "A thief steals secrets through dreams."
    assert body["uuid"]
    assert body["certification"]["name"] == "PG-13"
    assert {genre["name"] for genre in body["genres"]} == {"Sci-Fi", "Thriller"}
    assert [director["name"] for director in body["directors"]] == ["Christopher Nolan"]
    assert [star["name"] for star in body["stars"]] == ["Leonardo DiCaprio"]


async def test_optional_fields_are_null_when_missing(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)

    body = (await client.get(f"/movies/{movies['Titanic'].id}/")).json()

    assert body["meta_score"] is None
    assert body["gross"] is None


async def test_movie_with_several_stars(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    movies, _ = await create_sample_movies(db_session)

    body = (await client.get(f"/movies/{movies['The Godfather'].id}/")).json()

    assert {star["name"] for star in body["stars"]} == {"Marlon Brando", "Al Pacino"}


async def test_unknown_movie_returns_404(client: AsyncClient) -> None:
    response = await client.get("/movies/9999/")

    assert response.status_code == 404


async def test_invalid_movie_id_returns_422(client: AsyncClient) -> None:
    for movie_id in ("0", "-1", "abc", "99999999999"):
        response = await client.get(f"/movies/{movie_id}/")
        assert response.status_code == 422, movie_id


# ---- genres ----


async def test_genres_with_movie_counts_sorted_by_name(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)

    response = await client.get("/genres/")

    assert response.status_code == 200
    assert [(genre["name"], genre["movies_count"]) for genre in response.json()] == [
        ("Action", 1),
        ("Crime", 1),
        ("Drama", 3),
        ("Romance", 1),
        ("Sci-Fi", 3),
        ("Thriller", 1),
    ]


async def test_genre_without_movies_has_zero_count(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)
    db_session.add(Genre(name="Western"))
    await db_session.commit()

    genres = {genre["name"]: genre["movies_count"] for genre in (await client.get("/genres/")).json()}

    assert genres["Western"] == 0


async def test_genres_list_is_empty_without_genres(client: AsyncClient) -> None:
    response = await client.get("/genres/")

    assert response.status_code == 200
    assert response.json() == []


async def test_genre_id_from_list_works_as_catalog_filter(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await create_sample_movies(db_session)
    genres = (await client.get("/genres/")).json()
    drama = next(genre for genre in genres if genre["name"] == "Drama")

    response = await client.get("/movies/", params={"genre_id": drama["id"]})

    assert response.json()["total_items"] == drama["movies_count"] == 3
