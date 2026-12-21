from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.movies.demo_data import DEMO_MOVIES
from src.movies.models import Certification, Director, Genre, Movie, Star


async def _get_or_create(db: AsyncSession, model, name: str, cache: dict):
    """Return the row with this name, creating it if needed (one lookup per name)."""
    if name not in cache:
        instance = await db.scalar(select(model).where(model.name == name))
        if instance is None:
            instance = model(name=name)
            db.add(instance)
        cache[name] = instance
    return cache[name]


async def seed_demo_movies(
    db: AsyncSession, movies_data: list[dict] | None = None
) -> int:
    """Insert demo movies that are not in the database yet.

    A movie is considered existing if a movie with the same name, year and
    duration is already stored. Genres, stars, directors and certifications
    are reused when they exist.

    Returns:
        The number of created movies.
    """
    data = DEMO_MOVIES if movies_data is None else movies_data
    certifications: dict[str, Certification] = {}
    genres: dict[str, Genre] = {}
    directors: dict[str, Director] = {}
    stars: dict[str, Star] = {}
    created = 0

    for row in data:
        exists = await db.scalar(
            select(Movie.id).where(
                Movie.name == row["name"],
                Movie.year == row["year"],
                Movie.time == row["time"],
            )
        )
        if exists is not None:
            continue

        db.add(
            Movie(
                name=row["name"],
                year=row["year"],
                time=row["time"],
                imdb=row["imdb"],
                votes=row["votes"],
                meta_score=row.get("meta_score"),
                gross=row.get("gross"),
                price=Decimal(row["price"]),
                description=row["description"],
                certification=await _get_or_create(
                    db, Certification, row["certification"], certifications
                ),
                genres=[await _get_or_create(db, Genre, n, genres) for n in row["genres"]],
                directors=[
                    await _get_or_create(db, Director, n, directors)
                    for n in row["directors"]
                ],
                stars=[await _get_or_create(db, Star, n, stars) for n in row["stars"]],
            )
        )
        created += 1

    await db.commit()
    return created
