from fastapi import FastAPI

from src.api_docs import API_DESCRIPTION, OPENAPI_TAGS
from src.docs_security import router as docs_router

from src.accounts.auth_router import router as auth_router
from src.accounts.admin_router import router as admin_router
from src.accounts.password_router import router as password_router
from src.accounts.router import router as accounts_router
from src.accounts.users_router import router as users_router
from src.cart.admin_router import router as cart_admin_router
from src.cart.router import router as cart_router
from src.orders.router import router as orders_router
from src.orders.admin_router import router as orders_admin_router
from src.movies.favorites_router import router as favorites_router
from src.movies.genres_router import router as genres_router
from src.movies.reactions_router import router as reactions_router
from src.movies.ratings_router import router as ratings_router
from src.movies.router import router as movies_router

app = FastAPI(
    title="Online Cinema API",
    version="0.1.0",
    description=API_DESCRIPTION,
    openapi_tags=OPENAPI_TAGS,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)

app.include_router(accounts_router)
app.include_router(docs_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(password_router)
app.include_router(admin_router)
app.include_router(favorites_router)
app.include_router(reactions_router)
app.include_router(ratings_router)
app.include_router(cart_router)
app.include_router(cart_admin_router)
app.include_router(orders_router)
app.include_router(orders_admin_router)
app.include_router(movies_router)
app.include_router(genres_router)


@app.get("/health", tags=["Service"], summary="Health check")
async def health() -> dict[str, str]:
    """Returns service status. Used for monitoring and Docker healthchecks."""
    return {"status": "ok"}
