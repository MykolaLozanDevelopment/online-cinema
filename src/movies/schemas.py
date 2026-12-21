from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MovieSortBy(str, Enum):
    NAME = "name"
    YEAR = "year"
    IMDB = "imdb"
    PRICE = "price"
    VOTES = "votes"


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class GenreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class MovieListItem(BaseModel):
    """Short movie description used in the catalog."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: UUID
    name: str
    year: int
    time: int
    imdb: float
    votes: int
    price: Decimal
    genres: list[GenreResponse]


class MovieListResponse(BaseModel):
    """A page of the movie catalog."""

    items: list[MovieListItem]
    page: int
    per_page: int
    total_items: int
    total_pages: int
