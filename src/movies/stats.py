from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.movies.models import MovieRating, MovieReaction


async def get_reaction_counts(db: AsyncSession, movie_id: int) -> tuple[int, int]:
    """Return the number of likes and dislikes of a movie."""
    likes, dislikes = (
        await db.execute(
            select(
                func.count(MovieReaction.user_id).filter(MovieReaction.is_like.is_(True)),
                func.count(MovieReaction.user_id).filter(MovieReaction.is_like.is_(False)),
            ).where(MovieReaction.movie_id == movie_id)
        )
    ).one()
    return likes, dislikes


async def get_rating_stats(
    db: AsyncSession, movie_id: int
) -> tuple[float | None, int]:
    """Return the average rating (one decimal place, or None) and the number of ratings."""
    average, count = (
        await db.execute(
            select(func.avg(MovieRating.rating), func.count(MovieRating.user_id)).where(
                MovieRating.movie_id == movie_id
            )
        )
    ).one()
    return (None if average is None else round(float(average), 1)), count
