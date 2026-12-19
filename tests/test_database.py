import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_engine, get_session_factory


@pytest.fixture(autouse=True)
def db_env(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("POSTGRES_USER", "user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "secret")
    monkeypatch.setenv("POSTGRES_DB", "cinema")
    monkeypatch.setenv("POSTGRES_HOST", "localhost")
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    yield
    get_engine.cache_clear()
    get_session_factory.cache_clear()


def test_engine_uses_asyncpg_and_settings() -> None:
    engine = get_engine()

    assert engine.url.drivername == "postgresql+asyncpg"
    assert engine.url.host == "localhost"
    assert engine.url.database == "cinema"


def test_engine_is_created_only_once() -> None:
    assert get_engine() is get_engine()


def test_session_factory_returns_async_session() -> None:
    session = get_session_factory()()

    assert isinstance(session, AsyncSession)


async def test_get_db_yields_async_session() -> None:
    from src.database import get_db

    generator = get_db()
    session = await anext(generator)

    assert isinstance(session, AsyncSession)
    await generator.aclose()
