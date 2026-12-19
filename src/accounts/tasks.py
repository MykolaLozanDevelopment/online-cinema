import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from src.accounts.services import delete_expired_activation_tokens
from src.celery_app import celery_app
from src.config import get_settings


async def _cleanup() -> int:
    # A new event loop is created for every task run, so the engine must not
    # reuse pooled connections between runs.
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with session_factory() as session:
            return await delete_expired_activation_tokens(session)
    finally:
        await engine.dispose()


@celery_app.task(name="accounts.delete_expired_activation_tokens")
def delete_expired_activation_tokens_task() -> int:
    """Periodic task: remove expired activation tokens. Returns deleted count."""
    return asyncio.run(_cleanup())
