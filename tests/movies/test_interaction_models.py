import pytest
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.models import User, UserGroupEnum
from src.movies.models import Favorite, Movie, MovieRating, MovieReaction
from tests.accounts.helpers import create_user_in_group
from tests.movies.helpers import create_sample_movies

TABLES = [Favorite, MovieReaction, MovieRating]


async def user_and_movie(db: AsyncSession) -> tuple[User, Movie]:
    user = await create_user_in_group(db, UserGroupEnum.USER, "user@example.com")
    movies, _ = await create_sample_movies(db)
    return user, movies["Inception"]


async def fill_all(db: AsyncSession, user: User, movie: Movie) -> None:
    ids = {"user_id": user.id, "movie_id": movie.id}
    await db.execute(insert(Favorite).values(**ids))
    await db.execute(insert(MovieReaction).values(**ids, is_like=True))
    await db.execute(insert(MovieRating).values(**ids, rating=8))
    await db.commit()


async def count(db: AsyncSession, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


@pytest.mark.parametrize("model", TABLES)
def test_primary_key_is_user_and_movie(model) -> None:
    keys = {column.name for column in model.__table__.primary_key.columns}

    assert keys == {"user_id", "movie_id"}


@pytest.mark.parametrize("model", TABLES)
async def test_pair_cannot_be_stored_twice(
    db_session: AsyncSession, model
) -> None:
    user, movie = await user_and_movie(db_session)
    extra = {Favorite: {}, MovieReaction: {"is_like": True}, MovieRating: {"rating": 5}}
    values = {"user_id": user.id, "movie_id": movie.id, **extra[model]}
    await db_session.execute(insert(model).values(**values))

    with pytest.raises(IntegrityError):
        await db_session.execute(insert(model).values(**values))


@pytest.mark.parametrize("model", TABLES)
async def test_unknown_user_or_movie_is_rejected(
    db_session: AsyncSession, model
) -> None:
    extra = {Favorite: {}, MovieReaction: {"is_like": True}, MovieRating: {"rating": 5}}

    with pytest.raises(IntegrityError):
        await db_session.execute(
            insert(model).values(user_id=9999, movie_id=9999, **extra[model])
        )


async def test_favorite_gets_added_at(db_session: AsyncSession) -> None:
    user, movie = await user_and_movie(db_session)
    await db_session.execute(insert(Favorite).values(user_id=user.id, movie_id=movie.id))
    await db_session.commit()

    assert await db_session.scalar(select(Favorite.added_at)) is not None


@pytest.mark.parametrize("rating", [1, 5, 10])
async def test_valid_ratings_are_accepted(db_session: AsyncSession, rating: int) -> None:
    user, movie = await user_and_movie(db_session)

    await db_session.execute(
        insert(MovieRating).values(user_id=user.id, movie_id=movie.id, rating=rating)
    )
    await db_session.commit()

    assert await db_session.scalar(select(MovieRating.rating)) == rating


@pytest.mark.parametrize("rating", [0, 11, -3])
async def test_ratings_outside_1_to_10_are_rejected(
    db_session: AsyncSession, rating: int
) -> None:
    user, movie = await user_and_movie(db_session)

    with pytest.raises(IntegrityError):
        await db_session.execute(
            insert(MovieRating).values(user_id=user.id, movie_id=movie.id, rating=rating)
        )


@pytest.mark.parametrize("is_like", [True, False])
async def test_reaction_stores_like_and_dislike(
    db_session: AsyncSession, is_like: bool
) -> None:
    user, movie = await user_and_movie(db_session)

    await db_session.execute(
        insert(MovieReaction).values(user_id=user.id, movie_id=movie.id, is_like=is_like)
    )
    await db_session.commit()

    assert await db_session.scalar(select(MovieReaction.is_like)) is is_like


@pytest.mark.parametrize("model", TABLES)
async def test_rows_are_deleted_with_the_movie(
    db_session: AsyncSession, model
) -> None:
    user, movie = await user_and_movie(db_session)
    await fill_all(db_session, user, movie)

    await db_session.execute(delete(Movie).where(Movie.id == movie.id))
    await db_session.commit()

    assert await count(db_session, model) == 0


@pytest.mark.parametrize("model", TABLES)
async def test_rows_are_deleted_with_the_user(
    db_session: AsyncSession, model
) -> None:
    user, movie = await user_and_movie(db_session)
    await fill_all(db_session, user, movie)

    await db_session.execute(delete(User).where(User.id == user.id))
    await db_session.commit()

    assert await count(db_session, model) == 0
