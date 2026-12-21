"""Fill the catalog with demo movies (safe to run several times).

Usage:
    python -m src.scripts.seed_movies
"""
import asyncio

from src.database import get_session_factory
from src.movies.services import seed_demo_movies


async def main() -> None:
    async with get_session_factory()() as session:
        created = await seed_demo_movies(session)
    print(f"Created movies: {created}")


if __name__ == "__main__":
    asyncio.run(main())
