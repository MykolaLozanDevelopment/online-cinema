import os
from collections.abc import AsyncGenerator

# Tests run on the host machine, so the database is reachable via localhost.
# Set before settings are read; a real env variable (e.g. in CI) still wins.
os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only-0123456789")
os.environ.setdefault("DOCS_USERNAME", "docs-user")
os.environ.setdefault("DOCS_PASSWORD", "docs-test-password-0123456789")

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import insert
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from src.accounts.models import UserGroup, UserGroupEnum
from src.config import get_settings
from src.database import Base, get_db
from src.main import app
from src.movies import models as movies_models  # noqa: F401
from src.cart import models as cart_models  # noqa: F401
from src.orders import models as orders_models  # noqa: F401


@pytest_asyncio.fixture
async def engine() -> AsyncGenerator[AsyncEngine, None]:
    """Fresh schema in the dedicated test database for every test."""
    settings = get_settings()
    url = make_url(settings.database_url).set(database=f"{settings.POSTGRES_DB}_test")
    test_engine = create_async_engine(url, poolclass=NullPool)

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield test_engine

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest_asyncio.fixture
async def db_session(engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Session with the default user groups already seeded."""
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        await session.execute(
            insert(UserGroup), [{"name": group} for group in UserGroupEnum]
        )
        await session.commit()
        yield session


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """HTTP client whose requests use the test database session."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()
