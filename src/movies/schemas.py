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


class NamedItem(BaseModel):
    """A director, a star or a certification."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class MovieDetail(BaseModel):
    """Full movie description."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    uuid: UUID
    name: str
    year: int
    time: int
    imdb: float
    votes: int
    meta_score: float | None
    gross: float | None
    description: str
    price: Decimal
    certification: NamedItem
    genres: list[GenreResponse]
    directors: list[NamedItem]
    stars: list[NamedItem]


class GenreWithCount(BaseModel):
    """A genre with the number of movies in it."""

    id: int
    name: str
    movies_count: int


class ReactionType(str, Enum):
    LIKE = "like"
    DISLIKE = "dislike"


class ReactionRequest(BaseModel):
    """A user's reaction to a movie."""

    reaction: ReactionType


class ReactionSummary(BaseModel):
    """Likes and dislikes of a movie and the reaction of the current user."""

    likes: int
    dislikes: int
    my_reaction: ReactionType | None
