from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from src.accounts.models import UserGroupEnum
from src.accounts.validators import validate_password_complexity


class UserRegisterRequest(BaseModel):
    """Payload for registering a new user."""

    email: EmailStr = Field(description="Unique email used for login.", examples=["user@example.com"])
    password: str = Field(
        description=(
            "At least 8 characters, with a lowercase letter, an uppercase letter, "
            "a digit and a special character."
        ),
        examples=["Str0ng!Pass"],
    )

    @field_validator("password")
    @classmethod
    def password_must_be_complex(cls, value: str) -> str:
        return validate_password_complexity(value)


class UserRegisterResponse(BaseModel):
    """Data returned after successful registration."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    is_active: bool


class MessageResponse(BaseModel):
    """Generic response with a human-readable message."""

    message: str


class ActivateAccountRequest(BaseModel):
    """Payload for activating an account with the token from the email."""

    email: EmailStr = Field(examples=["user@example.com"])
    token: str = Field(description="Activation token received by email.", min_length=1)


class ResendActivationRequest(BaseModel):
    """Payload for requesting a new activation token."""

    email: EmailStr = Field(examples=["user@example.com"])


class LoginRequest(BaseModel):
    """Credentials for logging in."""

    email: EmailStr = Field(examples=["user@example.com"])
    password: str = Field(min_length=1, examples=["Str0ng!Pass"])


class TokenPairResponse(BaseModel):
    """Access and refresh JWT tokens issued on login."""

    access_token: str = Field(description="Short-lived token for API requests.")
    refresh_token: str = Field(
        description="Long-lived token used to obtain a new access token."
    )
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    """Payload carrying a refresh token."""

    refresh_token: str = Field(min_length=1, description="Refresh token from login.")


class AccessTokenResponse(BaseModel):
    """A new access token issued from a refresh token."""

    access_token: str
    token_type: str = "bearer"


class CurrentUserResponse(BaseModel):
    """The authenticated user."""

    id: int
    email: EmailStr
    is_active: bool
    group: str = Field(description="User group: USER, MODERATOR or ADMIN.")


class ChangePasswordRequest(BaseModel):
    """Payload for changing the password when the old one is known."""

    old_password: str = Field(min_length=1, examples=["Str0ng!Pass"])
    new_password: str = Field(
        description=(
            "At least 8 characters, with a lowercase letter, an uppercase letter, "
            "a digit and a special character."
        ),
        examples=["N3w!Passw0rd"],
    )

    @field_validator("new_password")
    @classmethod
    def password_must_be_complex(cls, value: str) -> str:
        return validate_password_complexity(value)


class ForgotPasswordRequest(BaseModel):
    """Payload for requesting a password reset email."""

    email: EmailStr = Field(examples=["user@example.com"])


class ResetPasswordRequest(BaseModel):
    """Payload for setting a new password with a reset token."""

    email: EmailStr = Field(examples=["user@example.com"])
    token: str = Field(min_length=1, description="Reset token received by email.")
    new_password: str = Field(
        description=(
            "At least 8 characters, with a lowercase letter, an uppercase letter, "
            "a digit and a special character."
        ),
        examples=["N3w!Passw0rd"],
    )

    @field_validator("new_password")
    @classmethod
    def password_must_be_complex(cls, value: str) -> str:
        return validate_password_complexity(value)


class ChangeGroupRequest(BaseModel):
    """Payload for moving a user to another group."""

    group: UserGroupEnum = Field(description="Target group: USER, MODERATOR or ADMIN.")
