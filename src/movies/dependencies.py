from fastapi import Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.movies.models import Movie


async def get_existing_movie_id(
    movie_id: int = Path(ge=1, le=2_147_483_647, description="Movie id."),
    db: AsyncSession = Depends(get_db),
) -> int:
    """Return the movie id from the path if such a movie exists.

    Raises:
        HTTPException: 404 if there is no movie with this id.
    """
    exists = await db.scalar(select(Movie.id).where(Movie.id == movie_id))
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found."
        )
    return movie_id
