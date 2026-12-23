from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from src.config import get_settings
from src.main import app

DOC_URLS = ["/docs", "/redoc", "/openapi.json"]


@pytest_asyncio.fixture
async def anonymous() -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client


def credentials() -> tuple[str, str]:
    settings = get_settings()
    return settings.DOCS_USERNAME, settings.DOCS_PASSWORD


@pytest.mark.parametrize("url", DOC_URLS)
async def test_documentation_requires_credentials(
    anonymous: AsyncClient, url: str
) -> None:
    response = await anonymous.get(url)

    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic")


@pytest.mark.parametrize("url", DOC_URLS)
async def test_wrong_password_is_rejected(anonymous: AsyncClient, url: str) -> None:
    username, _ = credentials()

    response = await anonymous.get(url, auth=(username, "wrong-password"))

    assert response.status_code == 401


@pytest.mark.parametrize("url", DOC_URLS)
async def test_wrong_username_is_rejected(anonymous: AsyncClient, url: str) -> None:
    _, password = credentials()

    response = await anonymous.get(url, auth=("someone-else", password))

    assert response.status_code == 401


@pytest.mark.parametrize("url", DOC_URLS)
async def test_non_ascii_credentials_are_rejected_not_crashed(
    anonymous: AsyncClient, url: str
) -> None:
    response = await anonymous.get(url, auth=("користувач", "пароль"))

    assert response.status_code == 401


@pytest.mark.parametrize("url", DOC_URLS)
async def test_bearer_token_does_not_open_documentation(
    anonymous: AsyncClient, url: str
) -> None:
    response = await anonymous.get(url, headers={"Authorization": "Bearer abc"})

    assert response.status_code == 401


async def test_swagger_ui_opens_with_valid_credentials(
    anonymous: AsyncClient,
) -> None:
    response = await anonymous.get("/docs", auth=credentials())

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "swagger-ui" in response.text
    assert "/openapi.json" in response.text


async def test_redoc_opens_with_valid_credentials(anonymous: AsyncClient) -> None:
    response = await anonymous.get("/redoc", auth=credentials())

    assert response.status_code == 200
    assert "redoc" in response.text


async def test_openapi_schema_opens_with_valid_credentials(
    anonymous: AsyncClient,
) -> None:
    response = await anonymous.get("/openapi.json", auth=credentials())

    assert response.status_code == 200
    body = response.json()
    assert body["info"]["title"] == "Online Cinema API"
    assert "/health" in body["paths"]


async def test_documentation_routes_are_not_part_of_the_schema() -> None:
    paths = app.openapi()["paths"]

    for url in DOC_URLS:
        assert url not in paths


async def test_api_endpoints_stay_open(anonymous: AsyncClient) -> None:
    response = await anonymous.get("/health")

    assert response.status_code == 200
