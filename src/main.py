from fastapi import FastAPI

app = FastAPI(
    title="Online Cinema API",
    version="0.1.0",
    description="Online cinema platform: accounts, movies, cart and orders.",
)


@app.get("/health", tags=["Service"], summary="Health check")
async def health() -> dict[str, str]:
    """Returns service status. Used for monitoring and Docker healthchecks."""
    return {"status": "ok"}
