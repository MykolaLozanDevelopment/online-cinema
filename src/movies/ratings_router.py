from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.database import get_db
from src.movies.dependencies import get_existing_movie_id
from src.movies.models import MovieRating
from src.movies.schemas import RatingRequest, RatingSummary

router = APIRouter(prefix="/movies", tags=["Ratings"])


async def get_rating_summary(
    db: AsyncSession, movie_id: int, user_id: int
) -> RatingSummary:
    """Calculate the average rating of a movie and find the user's own rating."""
    average, count = (
        await db.execute(
            select(func.avg(MovieRating.rating), func.count(MovieRating.user_id)).where(
                MovieRating.movie_id == movie_id
            )
        )
    ).one()

    my_rating = await db.scalar(
        select(MovieRating.rating).where(
            MovieRating.user_id == user_id, MovieRating.movie_id == movie_id
        )
    )
    return RatingSummary(
        average_rating=None if average is None else round(float(average), 1),
        ratings_count=count,
        my_rating=my_rating,
    )


@router.put(
    "/{movie_id}/rating/",
    response_model=RatingSummary,
    summary="Rate a movie from 1 to 10",
    description=(
        "Sets the rating of the authenticated user for the movie (a whole number "
        "from 1 to 10). A user has one rating per movie: a new one replaces the "
        "previous one, and repeating the same request changes nothing. Returns "
        "the average rating (rounded to one decimal place), the number of "
        "ratings and the user's own rating."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Movie not found."},
        422: {"description": "The rating is not a whole number from 1 to 10."},
    },
)
async def set_rating(
    data: RatingRequest,
    user: User = Depends(get_current_user),
    movie_id: int = Depends(get_existing_movie_id),
    db: AsyncSession = Depends(get_db),
) -> RatingSummary:
    await db.execute(
        insert(MovieRating)
        .values(user_id=user.id, movie_id=movie_id, rating=data.rating)
        .on_conflict_do_update(
            index_elements=[MovieRating.user_id, MovieRating.movie_id],
            set_={"rating": data.rating},
        )
    )
    await db.commit()
    return await get_rating_summary(db, movie_id, user.id)


@router.delete(
    "/{movie_id}/rating/",
    response_model=RatingSummary,
    summary="Remove your rating",
    description=(
        "Removes the rating of the authenticated user for the movie. Repeating "
        "the request is safe: it also succeeds if there was no rating. "
        "Returns the updated average rating and number of ratings."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Movie not found."},
    },
)
async def remove_rating(
    user: User = Depends(get_current_user),
    movie_id: int = Depends(get_existing_movie_id),
    db: AsyncSession = Depends(get_db),
) -> RatingSummary:
    await db.execute(
        delete(MovieRating).where(
            MovieRating.user_id == user.id, MovieRating.movie_id == movie_id
        )
    )
    await db.commit()
    return await get_rating_summary(db, movie_id, user.id)
