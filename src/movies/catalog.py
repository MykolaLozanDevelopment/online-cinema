import math
from collections.abc import Sequence
from dataclasses import dataclass

from fastapi import Query
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.movies.models import Director, Movie, Star
from src.movies.schemas import (
    MovieListItem,
    MovieListResponse,
    MovieSortBy,
    SortOrder,
)

SORT_COLUMNS = {
    MovieSortBy.NAME: Movie.name,
    MovieSortBy.YEAR: Movie.year,
    MovieSortBy.IMDB: Movie.imdb,
    MovieSortBy.PRICE: Movie.price,
    MovieSortBy.VOTES: Movie.votes,
}


@dataclass
class CatalogParams:
    """Query parameters shared by every endpoint that lists movies."""

    page: int
    per_page: int
    search: str | None
    year: int | None
    min_imdb: float | None
    max_imdb: float | None
    genre_id: int | None
    sort_by: MovieSortBy | None
    order: SortOrder


def get_catalog_params(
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
) -> CatalogParams:
    return CatalogParams(
        page=page,
        per_page=per_page,
        search=search,
        year=year,
        min_imdb=min_imdb,
        max_imdb=max_imdb,
        genre_id=genre_id,
        sort_by=sort_by,
        order=order,
    )


def _escape_like(value: str) -> str:
    """Escape LIKE wildcards so user input is matched literally."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _build_filters(params: CatalogParams) -> list[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = []

    if params.search is not None:
        pattern = f"%{_escape_like(params.search)}%"
        filters.append(
            or_(
                Movie.name.ilike(pattern, escape="\\"),
                Movie.description.ilike(pattern, escape="\\"),
                Movie.stars.any(Star.name.ilike(pattern, escape="\\")),
                Movie.directors.any(Director.name.ilike(pattern, escape="\\")),
            )
        )
    if params.year is not None:
        filters.append(Movie.year == params.year)
    if params.min_imdb is not None:
        filters.append(Movie.imdb >= params.min_imdb)
    if params.max_imdb is not None:
        filters.append(Movie.imdb <= params.max_imdb)
    if params.genre_id is not None:
        filters.append(Movie.genres.any(id=params.genre_id))

    return filters


async def fetch_catalog(
    db: AsyncSession,
    params: CatalogParams,
    extra_filters: Sequence[ColumnElement[bool]] = (),
    default_ordering: Sequence[ColumnElement] | None = None,
) -> MovieListResponse:
    """Return one page of movies for the given search, filters and sorting.

    `extra_filters` narrow the set of movies (for example, to favorites of a
    user). `default_ordering` is used when `sort_by` is not given; by default
    the most recently added movies come first.
    """
    filters = [*extra_filters, *_build_filters(params)]

    if params.sort_by is None:
        ordering = list(default_ordering or [Movie.id.desc()])
    else:
        column = SORT_COLUMNS[params.sort_by]
        direction = column.asc() if params.order == SortOrder.ASC else column.desc()
        ordering = [direction, Movie.id.asc()]

    total_items = await db.scalar(select(func.count(Movie.id)).where(*filters))
    movies = await db.scalars(
        select(Movie)
        .options(selectinload(Movie.genres))
        .where(*filters)
        .order_by(*ordering)
        .limit(params.per_page)
        .offset((params.page - 1) * params.per_page)
    )

    return MovieListResponse(
        items=[MovieListItem.model_validate(movie) for movie in movies],
        page=params.page,
        per_page=params.per_page,
        total_items=total_items,
        total_pages=math.ceil(total_items / params.per_page),
    )
