from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.database import get_db
from src.movies.dependencies import get_existing_movie_id
from src.movies.models import MovieReaction
from src.movies.schemas import ReactionRequest, ReactionSummary, ReactionType

router = APIRouter(prefix="/movies", tags=["Reactions"])


async def get_reaction_summary(
    db: AsyncSession, movie_id: int, user_id: int
) -> ReactionSummary:
    """Count likes and dislikes of a movie and find the user's own reaction."""
    likes, dislikes = (
        await db.execute(
            select(
                func.count(MovieReaction.user_id).filter(MovieReaction.is_like.is_(True)),
                func.count(MovieReaction.user_id).filter(MovieReaction.is_like.is_(False)),
            ).where(MovieReaction.movie_id == movie_id)
        )
    ).one()

    is_like = await db.scalar(
        select(MovieReaction.is_like).where(
            MovieReaction.user_id == user_id, MovieReaction.movie_id == movie_id
        )
    )
    my_reaction = (
        None
        if is_like is None
        else ReactionType.LIKE if is_like else ReactionType.DISLIKE
    )
    return ReactionSummary(likes=likes, dislikes=dislikes, my_reaction=my_reaction)


@router.put(
    "/{movie_id}/reaction/",
    response_model=ReactionSummary,
    summary="Like or dislike a movie",
    description=(
        "Sets the reaction of the authenticated user to the movie: `like` or "
        "`dislike`. A user has one reaction per movie: a new one replaces the "
        "previous one, and repeating the same request changes nothing. "
        "Returns the updated numbers of likes and dislikes."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Movie not found."},
        422: {"description": "Unknown reaction. Use `like` or `dislike`."},
    },
)
async def set_reaction(
    data: ReactionRequest,
    user: User = Depends(get_current_user),
    movie_id: int = Depends(get_existing_movie_id),
    db: AsyncSession = Depends(get_db),
) -> ReactionSummary:
    is_like = data.reaction == ReactionType.LIKE
    await db.execute(
        insert(MovieReaction)
        .values(user_id=user.id, movie_id=movie_id, is_like=is_like)
        .on_conflict_do_update(
            index_elements=[MovieReaction.user_id, MovieReaction.movie_id],
            set_={"is_like": is_like},
        )
    )
    await db.commit()
    return await get_reaction_summary(db, movie_id, user.id)


@router.delete(
    "/{movie_id}/reaction/",
    response_model=ReactionSummary,
    summary="Remove your like or dislike",
    description=(
        "Removes the reaction of the authenticated user to the movie. Repeating "
        "the request is safe: it also succeeds if there was no reaction. "
        "Returns the updated numbers of likes and dislikes."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Movie not found."},
    },
)
async def remove_reaction(
    user: User = Depends(get_current_user),
    movie_id: int = Depends(get_existing_movie_id),
    db: AsyncSession = Depends(get_db),
) -> ReactionSummary:
    await db.execute(
        delete(MovieReaction).where(
            MovieReaction.user_id == user.id, MovieReaction.movie_id == movie_id
        )
    )
    await db.commit()
    return await get_reaction_summary(db, movie_id, user.id)
