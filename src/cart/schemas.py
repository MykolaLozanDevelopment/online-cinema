from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from src.movies.schemas import GenreResponse


class CartAddRequest(BaseModel):
    """Payload for adding a movie to the cart."""

    movie_id: int = Field(ge=1, le=2_147_483_647, description="Id of the movie.")


class CartItemResponse(BaseModel):
    """A movie in the cart."""

    movie_id: int
    name: str
    year: int
    price: Decimal
    genres: list[GenreResponse]
    added_at: datetime


class CartResponse(BaseModel):
    """The contents of a cart."""

    items: list[CartItemResponse]
    total_items: int
    total_price: Decimal
