from src.accounts.security import hash_password, verify_password


def test_hash_is_not_plain_password() -> None:
    hashed = hash_password("Str0ng!Pass")

    assert hashed != "Str0ng!Pass"
    assert hashed.startswith("$argon2")


def test_same_password_gives_different_hashes() -> None:
    assert hash_password("Str0ng!Pass") != hash_password("Str0ng!Pass")


def test_verify_correct_password() -> None:
    hashed = hash_password("Str0ng!Pass")

    assert verify_password("Str0ng!Pass", hashed) is True


def test_verify_wrong_password() -> None:
    hashed = hash_password("Str0ng!Pass")

    assert verify_password("Wr0ng!Pass", hashed) is False


def test_verify_invalid_hash_returns_false() -> None:
    assert verify_password("Str0ng!Pass", "not-a-hash") is False
