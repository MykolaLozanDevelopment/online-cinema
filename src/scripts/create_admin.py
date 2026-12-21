"""Create the first administrator.

Usage:
    python -m src.scripts.create_admin admin@example.com 'Str0ng!Pass'
"""
import asyncio
import sys

from src.accounts.services import create_admin
from src.database import get_session_factory


async def main(email: str, password: str) -> None:
    async with get_session_factory()() as session:
        user = await create_admin(session, email, password)
    print(f"Administrator ready: {user.email} (id={user.id})")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m src.scripts.create_admin <email> <password>")
    try:
        asyncio.run(main(sys.argv[1], sys.argv[2]))
    except ValueError as error:
        sys.exit(f"Error: {error}")
