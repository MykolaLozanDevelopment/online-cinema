import re

MIN_PASSWORD_LENGTH = 8


def validate_password_complexity(password: str) -> str:
    """Validate password complexity and return the password if it is valid.

    Rules: at least 8 characters, one lowercase letter, one uppercase letter,
    one digit and one special character.

    Raises:
        ValueError: if the password does not meet the requirements.
    """
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must contain at least {MIN_PASSWORD_LENGTH} characters."
        )
    if not re.search(r"[a-z]", password):
        raise ValueError("Password must contain at least one lowercase letter.")
    if not re.search(r"[A-Z]", password):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not re.search(r"\d", password):
        raise ValueError("Password must contain at least one digit.")
    if not re.search(r"[^\w\s]", password):
        raise ValueError("Password must contain at least one special character.")
    return password
