from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.accounts.schemas import MessageResponse
from src.database import get_db
from src.movies.catalog import CatalogParams, fetch_catalog, get_catalog_params
from src.movies.dependencies import get_existing_movie_id
from src.movies.models import Favorite, Movie
from src.movies.schemas import MovieListResponse

router = APIRouter(prefix="/movies", tags=["Favorites"])


@router.get(
    "/favorites/",
    response_model=MovieListResponse,
    summary="List favorite movies",
    description=(
        "Returns the favorite movies of the authenticated user. Supports the same "
        "search, filters, sorting and pagination as `GET /movies/`. Without "
        "`sort_by`, the most recently added favorites come first."
    ),
    responses={401: {"description": "Missing, invalid or expired access token."}},
)
async def list_favorites(
    user: User = Depends(get_current_user),
    params: CatalogParams = Depends(get_catalog_params),
    db: AsyncSession = Depends(get_db),
) -> MovieListResponse:
    favorite_ids = select(Favorite.movie_id).where(Favorite.user_id == user.id)
    added_at = (
        select(Favorite.added_at)
        .where(Favorite.user_id == user.id, Favorite.movie_id == Movie.id)
        .scalar_subquery()
    )
    return await fetch_catalog(
        db,
        params,
        extra_filters=[Movie.id.in_(favorite_ids)],
        default_ordering=[added_at.desc(), Movie.id.desc()],
    )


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
