from src.config import Settings


def test_database_url_is_built_from_settings() -> None:
    settings = Settings(
        POSTGRES_USER="user",
        POSTGRES_PASSWORD="secret",
        POSTGRES_DB="cinema",
        POSTGRES_HOST="localhost",
        POSTGRES_PORT=5433,
    )

    assert settings.database_url == (
        "postgresql+asyncpg://user:secret@localhost:5433/cinema"
    )
