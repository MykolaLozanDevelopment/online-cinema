import pytest
from pydantic import ValidationError

from src.accounts.schemas import UserRegisterRequest, UserRegisterResponse


def test_valid_register_request() -> None:
    data = UserRegisterRequest(email="user@example.com", password="Str0ng!Pass")

    assert data.email == "user@example.com"
    assert data.password == "Str0ng!Pass"


def test_invalid_email_is_rejected() -> None:
    with pytest.raises(ValidationError):
        UserRegisterRequest(email="not-an-email", password="Str0ng!Pass")


def test_weak_password_is_rejected() -> None:
    with pytest.raises(ValidationError, match="at least 8 characters"):
        UserRegisterRequest(email="user@example.com", password="Ab1!")


def test_register_response_can_be_built_from_object() -> None:
    class FakeUser:
        id = 1
        email = "user@example.com"
        is_active = False

    response = UserRegisterResponse.model_validate(FakeUser())

    assert response.id == 1
    assert response.is_active is False
