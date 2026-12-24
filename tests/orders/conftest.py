from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from src.database import get_db
from src.main import app


@pytest_asyncio.fixture
async def concurrent_client(
    engine: AsyncEngine,
) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client where every request gets its own database session.

    The ordinary `client` fixture shares one session between all requests, so it
    cannot reproduce parallel requests.
    """
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    app.dependency_overrides.pop(get_db, None)
