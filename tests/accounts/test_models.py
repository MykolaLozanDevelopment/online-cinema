from sqlalchemy.orm import configure_mappers

from src.accounts.models import (
    ActivationToken,
    GenderEnum,
    PasswordResetToken,
    RefreshToken,
    User,
    UserGroup,
    UserGroupEnum,
    UserProfile,
)


def test_mappers_are_configured_correctly() -> None:
    configure_mappers()


def test_table_names() -> None:
    assert UserGroup.__tablename__ == "user_groups"
    assert User.__tablename__ == "users"
    assert UserProfile.__tablename__ == "user_profiles"
    assert ActivationToken.__tablename__ == "activation_tokens"
    assert PasswordResetToken.__tablename__ == "password_reset_tokens"
    assert RefreshToken.__tablename__ == "refresh_tokens"


def test_user_groups_enum_values() -> None:
    assert {group.value for group in UserGroupEnum} == {"USER", "MODERATOR", "ADMIN"}


def test_gender_enum_values() -> None:
    assert {gender.value for gender in GenderEnum} == {"MAN", "WOMAN"}


def test_user_email_is_unique_and_required() -> None:
    email = User.__table__.c.email

    assert email.unique is True
    assert email.nullable is False


def test_user_is_inactive_by_default() -> None:
    assert User.__table__.c.is_active.default.arg is False


def test_one_to_one_tokens_have_unique_user_id() -> None:
    assert ActivationToken.__table__.c.user_id.unique is True
    assert PasswordResetToken.__table__.c.user_id.unique is True
    assert UserProfile.__table__.c.user_id.unique is True


def test_user_can_have_many_refresh_tokens() -> None:
    assert RefreshToken.__table__.c.user_id.unique is not True
    assert RefreshToken.__table__.c.token.unique is True


def test_profile_fields_are_optional() -> None:
    columns = UserProfile.__table__.c

    for name in ("first_name", "last_name", "avatar", "gender", "date_of_birth", "info"):
        assert columns[name].nullable is True
