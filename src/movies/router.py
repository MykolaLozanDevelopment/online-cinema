from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database import get_db
from src.movies.catalog import CatalogParams, fetch_catalog, get_catalog_params
from src.movies.models import Movie
from src.movies.schemas import MovieDetail, MovieListResponse
from src.movies.stats import get_rating_stats, get_reaction_counts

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
        "directors, stars, price and IMDb data, plus the number of likes and "
        "dislikes and the average rating given by users of this site."
    ),
    responses={404: {"description": "Movie not found."}},
)
async def get_movie(
    movie_id: int = Path(ge=1, le=2_147_483_647, description="Movie id."),
    db: AsyncSession = Depends(get_db),
) -> MovieDetail:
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
    likes, dislikes = await get_reaction_counts(db, movie_id)
    average_rating, ratings_count = await get_rating_stats(db, movie_id)
    return MovieDetail.model_validate(movie).model_copy(
        update={
            "likes_count": likes,
            "dislikes_count": dislikes,
            "average_rating": average_rating,
            "ratings_count": ratings_count,
        }
    )
