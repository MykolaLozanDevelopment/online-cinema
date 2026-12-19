from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Return an argon2 hash of the given plain-text password."""
    return _hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Check a plain-text password against its argon2 hash."""
    try:
        return _hasher.verify(hashed_password, password)
    except (VerificationError, InvalidHashError):
        return False
