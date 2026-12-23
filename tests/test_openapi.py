import pytest

from src.main import app

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}

# Endpoints that work without an access token. Every other endpoint must be protected.
PUBLIC = {
    ("GET", "/health"),
    ("POST", "/accounts/register/"),
    ("POST", "/accounts/activate/"),
    ("POST", "/accounts/resend-activation/"),
    ("POST", "/accounts/login/"),
    ("POST", "/accounts/refresh/"),
    ("POST", "/accounts/logout/"),
    ("POST", "/accounts/forgot-password/"),
    ("POST", "/accounts/reset-password/"),
    ("GET", "/movies/"),
    ("GET", "/movies/{movie_id}/"),
    ("GET", "/genres/"),
}

SCHEMA = app.openapi()
OPERATIONS = [
    (method.upper(), path, operation)
    for path, methods in SCHEMA["paths"].items()
    for method, operation in methods.items()
    if method in HTTP_METHODS
]
PROTECTED = [item for item in OPERATIONS if (item[0], item[1]) not in PUBLIC]
IDS = [f"{method} {path}" for method, path, _ in OPERATIONS]
PROTECTED_IDS = [f"{method} {path}" for method, path, _ in PROTECTED]


def test_openapi_version_and_metadata() -> None:
    assert SCHEMA["openapi"].startswith("3.")
    assert SCHEMA["info"]["title"] == "Online Cinema API"
    assert "Getting started" in SCHEMA["info"]["description"]


def test_all_public_endpoints_exist() -> None:
    existing = {(method, path) for method, path, _ in OPERATIONS}

    assert PUBLIC <= existing


@pytest.mark.parametrize(("method", "path", "operation"), OPERATIONS, ids=IDS)
def test_operation_is_documented(method: str, path: str, operation: dict) -> None:
    assert operation.get("summary"), "summary is missing"
    assert operation.get("description"), "description is missing"
    assert operation.get("tags"), "tags are missing"


def test_every_used_tag_is_described() -> None:
    described = {tag["name"] for tag in SCHEMA["tags"]}
    used = {tag for _, _, operation in OPERATIONS for tag in operation["tags"]}

    assert used <= described


def test_every_described_tag_is_used() -> None:
    described = {tag["name"] for tag in SCHEMA["tags"]}
    used = {tag for _, _, operation in OPERATIONS for tag in operation["tags"]}

    assert described <= used


@pytest.mark.parametrize(
    ("method", "path", "operation"), PROTECTED, ids=PROTECTED_IDS
)
def test_protected_operation_requires_a_token_and_documents_401(
    method: str, path: str, operation: dict
) -> None:
    assert operation.get("security"), "the endpoint is not protected"
    assert "401" in operation["responses"], "401 is not documented"


@pytest.mark.parametrize(
    ("method", "path", "operation"),
    [item for item in OPERATIONS if (item[0], item[1]) in PUBLIC],
    ids=[f"{m} {p}" for m, p, _ in OPERATIONS if (m, p) in PUBLIC],
)
def test_public_operation_has_no_security_requirement(
    method: str, path: str, operation: dict
) -> None:
    assert not operation.get("security")


@pytest.mark.parametrize(
    ("method", "path", "operation"),
    [item for item in OPERATIONS if item[1].startswith("/admin/")],
    ids=[f"{m} {p}" for m, p, _ in OPERATIONS if p.startswith("/admin/")],
)
def test_admin_operation_documents_403(
    method: str, path: str, operation: dict
) -> None:
    assert "403" in operation["responses"]
