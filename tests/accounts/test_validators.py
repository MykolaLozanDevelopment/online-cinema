import pytest

from src.accounts.validators import validate_password_complexity


def test_valid_password_is_returned_unchanged() -> None:
    assert validate_password_complexity("Str0ng!Pass") == "Str0ng!Pass"


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("Sh0rt!", "at least 8 characters"),
        ("UPPER123!", "lowercase"),
        ("lower123!", "uppercase"),
        ("NoDigits!!", "digit"),
        ("NoSpecial123", "special character"),
    ],
)
def test_invalid_password_raises_with_reason(password: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        validate_password_complexity(password)
