from collections.abc import Awaitable, Callable
from email.message import EmailMessage

import aiosmtplib

from src.config import get_settings

EmailSender = Callable[[str, str], Awaitable[None]]


async def send_activation_email(email: str, token: str) -> None:
    """Send an account activation email containing the activation token."""
    settings = get_settings()

    message = EmailMessage()
    message["From"] = settings.EMAIL_FROM
    message["To"] = email
    message["Subject"] = "Activate your Online Cinema account"
    message.set_content(
        "Welcome to Online Cinema!\n\n"
        "To activate your account, send a POST request to "
        f"{settings.APP_BASE_URL}/accounts/activate/ with this body:\n"
        f'{{"email": "{email}", "token": "{token}"}}\n\n'
        "The token is valid for 24 hours."
    )

    await aiosmtplib.send(
        message, hostname=settings.SMTP_HOST, port=settings.SMTP_PORT
    )


def get_email_sender() -> EmailSender:
    """FastAPI dependency returning the activation email sender."""
    return send_activation_email


async def send_password_reset_email(email: str, token: str) -> None:
    """Send an email with a password reset token."""
    settings = get_settings()

    message = EmailMessage()
    message["From"] = settings.EMAIL_FROM
    message["To"] = email
    message["Subject"] = "Reset your Online Cinema password"
    message.set_content(
        "We received a request to reset your password.\n\n"
        "To set a new password, send a POST request to "
        f"{settings.APP_BASE_URL}/accounts/reset-password/ with this body:\n"
        f'{{"email": "{email}", "token": "{token}", "new_password": "<new password>"}}\n\n'
        "The token is valid for 1 hour. If you did not request this, ignore this email."
    )

    await aiosmtplib.send(
        message, hostname=settings.SMTP_HOST, port=settings.SMTP_PORT
    )


def get_password_reset_sender() -> EmailSender:
    """FastAPI dependency returning the password reset email sender."""
    return send_password_reset_email
