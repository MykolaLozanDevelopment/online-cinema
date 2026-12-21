from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.movies.models import Genre, movie_genres
from src.movies.schemas import GenreWithCount

router = APIRouter(prefix="/genres", tags=["Movies"])


@router.get(
    "/",
    response_model=list[GenreWithCount],
    summary="List genres with the number of movies",
    description=(
        "Returns all genres ordered by name, each with the number of movies in it "
        "(genres without movies have `movies_count` 0). To show the movies of a "
        "genre, use `GET /movies/?genre_id=<id>`."
    ),
)
async def list_genres(db: AsyncSession = Depends(get_db)) -> list[GenreWithCount]:
    rows = await db.execute(
        select(
            Genre.id,
            Genre.name,
            func.count(movie_genres.c.movie_id).label("movies_count"),
        )
        .outerjoin(movie_genres, movie_genres.c.genre_id == Genre.id)
        .group_by(Genre.id, Genre.name)
        .order_by(Genre.name)
    )
    return [
        GenreWithCount(id=row.id, name=row.name, movies_count=row.movies_count)
        for row in rows
    ]
