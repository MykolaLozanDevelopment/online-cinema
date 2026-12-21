from decimal import Decimal
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import configure_mappers, selectinload

from src.movies.models import (
    Certification,
    Director,
    Genre,
    Movie,
    Star,
    movie_directors,
    movie_genres,
    movie_stars,
)


def make_movie(certification: Certification, **overrides) -> Movie:
    values = {
        "name": "Inception",
        "year": 2010,
        "time": 148,
        "imdb": 8.8,
        "votes": 2_300_000,
        "description": "A thief who steals secrets through dreams.",
        "price": Decimal("9.99"),
        "certification": certification,
    }
    values.update(overrides)
    return Movie(**values)


# ---- structure ----


def test_mappers_are_configured_correctly() -> None:
    configure_mappers()


def test_table_names() -> None:
    assert Genre.__tablename__ == "genres"
    assert Star.__tablename__ == "stars"
    assert Director.__tablename__ == "directors"
    assert Certification.__tablename__ == "certifications"
    assert Movie.__tablename__ == "movies"


@pytest.mark.parametrize(
    ("table", "columns"),
    [
        (movie_genres, {"movie_id", "genre_id"}),
        (movie_directors, {"movie_id", "director_id"}),
        (movie_stars, {"movie_id", "star_id"}),
    ],
)
def test_association_tables_have_composite_primary_key(table, columns) -> None:
    assert {column.name for column in table.primary_key.columns} == columns


def test_optional_and_required_movie_fields() -> None:
    columns = Movie.__table__.c

    assert columns.meta_score.nullable is True
    assert columns.gross.nullable is True
    for name in ("name", "year", "time", "imdb", "votes", "description", "price"):
        assert columns[name].nullable is False
    assert columns.certification_id.nullable is False


# ---- database ----


async def test_movie_gets_unique_uuid_and_decimal_price(
    db_session: AsyncSession,
) -> None:
    certification = Certification(name="PG-13")
    first = make_movie(certification)
    second = make_movie(certification, name="Interstellar", time=169)
    db_session.add_all([first, second])
    await db_session.commit()

    assert isinstance(first.uuid, UUID)
    assert first.uuid != second.uuid
    assert first.price == Decimal("9.99")


async def test_movie_relationships_roundtrip(db_session: AsyncSession) -> None:
    movie = make_movie(
        Certification(name="PG-13"),
        genres=[Genre(name="Sci-Fi"), Genre(name="Thriller")],
        directors=[Director(name="Christopher Nolan")],
        stars=[Star(name="Leonardo DiCaprio"), Star(name="Elliot Page")],
    )
    db_session.add(movie)
    await db_session.commit()
    db_session.expunge_all()

    loaded = await db_session.scalar(
        select(Movie).options(
            selectinload(Movie.genres),
            selectinload(Movie.directors),
            selectinload(Movie.stars),
            selectinload(Movie.certification),
        )
    )

    assert {genre.name for genre in loaded.genres} == {"Sci-Fi", "Thriller"}
    assert [director.name for director in loaded.directors] == ["Christopher Nolan"]
    assert len(loaded.stars) == 2
    assert loaded.certification.name == "PG-13"


async def test_genre_knows_its_movies(db_session: AsyncSession) -> None:
    genre = Genre(name="Drama")
    db_session.add(make_movie(Certification(name="R"), genres=[genre]))
    await db_session.commit()
    db_session.expunge_all()

    loaded = await db_session.scalar(
        select(Genre).options(selectinload(Genre.movies)).where(Genre.name == "Drama")
    )

    assert [movie.name for movie in loaded.movies] == ["Inception"]


async def test_movie_name_year_time_must_be_unique(db_session: AsyncSession) -> None:
    certification = Certification(name="PG-13")
    db_session.add_all([make_movie(certification), make_movie(certification)])

    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_same_name_with_different_year_is_allowed(
    db_session: AsyncSession,
) -> None:
    certification = Certification(name="PG-13")
    db_session.add_all([make_movie(certification), make_movie(certification, year=2024)])

    await db_session.commit()


@pytest.mark.parametrize("model", [Genre, Star, Director, Certification])
async def test_names_are_unique(db_session: AsyncSession, model) -> None:
    db_session.add_all([model(name="Same"), model(name="Same")])

    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_movie_requires_certification(db_session: AsyncSession) -> None:
    db_session.add(make_movie(certification=None))

    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_meta_score_and_gross_are_optional(db_session: AsyncSession) -> None:
    movie = make_movie(Certification(name="PG-13"))
    db_session.add(movie)
    await db_session.commit()

    assert movie.meta_score is None
    assert movie.gross is None
