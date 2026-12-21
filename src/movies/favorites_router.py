from fastapi import APIRouter, Depends
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.accounts.schemas import MessageResponse
from src.database import get_db
from src.movies.dependencies import get_existing_movie_id
from src.movies.models import Favorite

router = APIRouter(prefix="/movies", tags=["Favorites"])


@router.put(
    "/{movie_id}/favorite/",
    response_model=MessageResponse,
    summary="Add a movie to favorites",
    description=(
        "Adds the movie to the favorites of the authenticated user. "
        "Repeating the request is safe: the movie stays in favorites once."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Movie not found."},
    },
)
async def add_to_favorites(
    user: User = Depends(get_current_user),
    movie_id: int = Depends(get_existing_movie_id),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await db.execute(
        insert(Favorite)
        .values(user_id=user.id, movie_id=movie_id)
        .on_conflict_do_nothing()
    )
    await db.commit()
    return MessageResponse(message="Movie is in your favorites.")


@router.delete(
    "/{movie_id}/favorite/",
    response_model=MessageResponse,
    summary="Remove a movie from favorites",
    description=(
        "Removes the movie from the favorites of the authenticated user. "
        "Repeating the request is safe: it also succeeds if the movie "
        "was not in favorites."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Movie not found."},
    },
)
async def remove_from_favorites(
    user: User = Depends(get_current_user),
    movie_id: int = Depends(get_existing_movie_id),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await db.execute(
        delete(Favorite).where(
            Favorite.user_id == user.id, Favorite.movie_id == movie_id
        )
    )
    await db.commit()
    return MessageResponse(message="Movie is not in your favorites.")
