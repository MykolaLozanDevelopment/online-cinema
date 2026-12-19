from fastapi import FastAPI

from src.accounts.router import router as accounts_router

app = FastAPI(
    title="Online Cinema API",
    version="0.1.0",
    description="Online cinema platform: accounts, movies, cart and orders.",
)

app.include_router(accounts_router)


@app.get("/health", tags=["Service"], summary="Health check")
async def health() -> dict[str, str]:
    """Returns service status. Used for monitoring and Docker healthchecks."""
    return {"status": "ok"}
