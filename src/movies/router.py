import math

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.movies.models import Director, Movie, Star
from src.movies.schemas import (
    MovieDetail,
    MovieListItem,
    MovieListResponse,
    MovieSortBy,
    SortOrder,
)

router = APIRouter(prefix="/movies", tags=["Movies"])

SORT_COLUMNS = {
    MovieSortBy.NAME: Movie.name,
    MovieSortBy.YEAR: Movie.year,
    MovieSortBy.IMDB: Movie.imdb,
    MovieSortBy.PRICE: Movie.price,
    MovieSortBy.VOTES: Movie.votes,
}


def _escape_like(value: str) -> str:
    """Escape LIKE wildcards so user input is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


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
    page: int = Query(1, ge=1, description="Page number, starting from 1."),
    per_page: int = Query(10, ge=1, le=20, description="Movies per page (1-20)."),
    search: str | None = Query(
        None,
        min_length=1,
        max_length=100,
        description="Text to look for in title, description, actors and directors.",
    ),
    year: int | None = Query(None, ge=1888, description="Release year."),
    min_imdb: float | None = Query(None, ge=0, le=10, description="Minimum IMDb rating."),
    max_imdb: float | None = Query(None, ge=0, le=10, description="Maximum IMDb rating."),
    genre_id: int | None = Query(None, ge=1, description="Only movies of this genre."),
    sort_by: MovieSortBy | None = Query(None, description="Field to sort by."),
    order: SortOrder = Query(SortOrder.DESC, description="Sort direction."),
    db: AsyncSession = Depends(get_db),
) -> MovieListResponse:
    filters = []

    if search is not None:
        pattern = f"%{_escape_like(search)}%"
        filters.append(
            or_(
                Movie.name.ilike(pattern, escape="\\"),
                Movie.description.ilike(pattern, escape="\\"),
                Movie.stars.any(Star.name.ilike(pattern, escape="\\")),
                Movie.directors.any(Director.name.ilike(pattern, escape="\\")),
            )
        )
    if year is not None:
        filters.append(Movie.year == year)
    if min_imdb is not None:
        filters.append(Movie.imdb >= min_imdb)
    if max_imdb is not None:
        filters.append(Movie.imdb <= max_imdb)
    if genre_id is not None:
        filters.append(Movie.genres.any(id=genre_id))

    if sort_by is None:
        ordering = [Movie.id.desc()]
    else:
        column = SORT_COLUMNS[sort_by]
        direction = column.asc() if order == SortOrder.ASC else column.desc()
        ordering = [direction, Movie.id.asc()]

    total_items = await db.scalar(select(func.count(Movie.id)).where(*filters))
    movies = await db.scalars(
        select(Movie)
        .options(selectinload(Movie.genres))
        .where(*filters)
        .order_by(*ordering)
        .limit(per_page)
        .offset((page - 1) * per_page)
    )

    return MovieListResponse(
        items=[MovieListItem.model_validate(movie) for movie in movies],
        page=page,
        per_page=per_page,
        total_items=total_items,
        total_pages=math.ceil(total_items / per_page),
    )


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
