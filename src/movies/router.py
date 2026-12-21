from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.movies.catalog import CatalogParams, fetch_catalog, get_catalog_params
from src.movies.models import Movie
from src.movies.schemas import MovieDetail, MovieListResponse

router = APIRouter(prefix="/movies", tags=["Movies"])


@router.get(
    "/",
    response_model=MovieListResponse,
    summary="Browse the movie catalog",
    description=(
        "Returns a page of movies. Supports search, filters and sorting; all "
        "parameters are optional and can be combined.\n\n"
        "- `search`: case-insensitive match in the title, description, actors "
        "and directors.\n"
        "- `year`, `min_imdb`, `max_imdb`, `genre_id`: filters.\n"
        "- `sort_by` and `order`: sorting. Without `sort_by` the most recently "
        "added movies come first (`order` is ignored in that case).\n"
        "- `page` and `per_page`: pagination. A page beyond the last one "
        "returns an empty list."
    ),
)
async def list_movies(
    params: CatalogParams = Depends(get_catalog_params),
    db: AsyncSession = Depends(get_db),
) -> MovieListResponse:
    return await fetch_catalog(db, params)


@router.get(
    "/{movie_id}/",
    response_model=MovieDetail,
    summary="Get movie details",
    description=(
        "Returns the full description of a movie: certification, genres, "
        "directors, stars, ratings and price."
    ),
    responses={404: {"description": "Movie not found."}},
)
async def get_movie(
    movie_id: int = Path(ge=1, le=2_147_483_647, description="Movie id."),
    db: AsyncSession = Depends(get_db),
) -> Movie:
    movie = await db.scalar(
        select(Movie)
        .options(
            selectinload(Movie.certification),
            selectinload(Movie.genres),
            selectinload(Movie.directors),
            selectinload(Movie.stars),
        )
        .where(Movie.id == movie_id)
    )
    if movie is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found."
        )
    return movie
