from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.movies.demo_data import DEMO_MOVIES
from src.movies.models import Certification, Director, Genre, Movie, Star
from src.movies.services import seed_demo_movies


async def count(db: AsyncSession, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


def test_demo_movies_are_unique_by_name_year_and_time() -> None:
    keys = [(movie["name"], movie["year"], movie["time"]) for movie in DEMO_MOVIES]

    assert len(keys) == len(set(keys))


async def test_seed_creates_all_movies(db_session: AsyncSession) -> None:
    created = await seed_demo_movies(db_session)

    assert created == len(DEMO_MOVIES)
    assert await count(db_session, Movie) == len(DEMO_MOVIES)


async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    await seed_demo_movies(db_session)
    before = [
        await count(db_session, model)
        for model in (Movie, Genre, Star, Director, Certification)
    ]

    created_again = await seed_demo_movies(db_session)

    assert created_again == 0
    assert before == [
        await count(db_session, model)
        for model in (Movie, Genre, Star, Director, Certification)
    ]


async def test_shared_names_are_created_once(db_session: AsyncSession) -> None:
    await seed_demo_movies(db_session)

    def unique(key: str) -> int:
        return len({name for movie in DEMO_MOVIES for name in movie[key]})

    assert await count(db_session, Genre) == unique("genres")
    assert await count(db_session, Star) == unique("stars")
    assert await count(db_session, Director) == unique("directors")
    assert await count(db_session, Certification) == len(
        {movie["certification"] for movie in DEMO_MOVIES}
    )


async def test_seed_skips_only_existing_movies(db_session: AsyncSession) -> None:
    await seed_demo_movies(db_session, DEMO_MOVIES[:3])

    created = await seed_demo_movies(db_session)

    assert created == len(DEMO_MOVIES) - 3
    assert await count(db_session, Movie) == len(DEMO_MOVIES)


async def test_seeded_catalog_is_available_through_api(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_demo_movies(db_session)

    response = await client.get("/movies/", params={"per_page": 20})

    assert response.json()["total_items"] == len(DEMO_MOVIES)
