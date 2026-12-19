from httpx import AsyncClient

EMAIL = "user@example.com"
PASSWORD = "Str0ng!Pass"


async def register_and_login(
    client: AsyncClient, sent_emails: list[tuple[str, str]]
) -> dict:
    """Register, activate and log in the test user; return the token pair."""
    await client.post(
        "/accounts/register/", json={"email": EMAIL, "password": PASSWORD}
    )
    await client.post(
        "/accounts/activate/", json={"email": EMAIL, "token": sent_emails[-1][1]}
    )
    response = await client.post(
        "/accounts/login/", json={"email": EMAIL, "password": PASSWORD}
    )
    return response.json()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
