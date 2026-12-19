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
