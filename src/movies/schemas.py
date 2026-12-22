from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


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
    likes_count: int = 0
    dislikes_count: int = 0
    average_rating: float | None = None
    ratings_count: int = 0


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


class RatingRequest(BaseModel):
    """A user's rating of a movie on a 10-point scale."""

    rating: int = Field(ge=1, le=10, description="Whole number from 1 to 10.")


class RatingSummary(BaseModel):
    """Average rating of a movie and the rating of the current user."""

    average_rating: float | None
    ratings_count: int
    my_rating: int | None
