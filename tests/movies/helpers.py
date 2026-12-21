from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from src.movies.models import Certification, Director, Genre, Movie, Star

SAMPLE_MOVIES = [
    {
        "name": "Inception",
        "year": 2010,
        "time": 148,
        "imdb": 8.8,
        "votes": 2_300_000,
        "price": "9.99",
        "description": "A thief steals secrets through dreams.",
        "certification": "PG-13",
        "genres": ["Sci-Fi", "Thriller"],
        "directors": ["Christopher Nolan"],
        "stars": ["Leonardo DiCaprio"],
    },
    {
        "name": "Interstellar",
        "year": 2014,
        "time": 169,
        "imdb": 8.7,
        "votes": 1_900_000,
        "price": "12.99",
        "description": "Explorers travel through a wormhole in space.",
        "certification": "PG-13",
        "genres": ["Sci-Fi", "Drama"],
        "directors": ["Christopher Nolan"],
        "stars": ["Matthew McConaughey"],
    },
    {
        "name": "The Godfather",
        "year": 1972,
        "time": 175,
        "imdb": 9.2,
        "votes": 1_800_000,
        "price": "7.99",
        "description": "The aging patriarch of a crime dynasty hands over his empire.",
        "certification": "R",
        "genres": ["Crime", "Drama"],
        "directors": ["Francis Ford Coppola"],
        "stars": ["Marlon Brando", "Al Pacino"],
    },
    {
        "name": "Titanic",
        "year": 1997,
        "time": 194,
        "imdb": 7.9,
        "votes": 1_200_000,
        "price": "6.99",
        "description": "A love story aboard the doomed ocean liner.",
        "certification": "PG-13",
        "genres": ["Drama", "Romance"],
        "directors": ["James Cameron"],
        "stars": ["Leonardo DiCaprio", "Kate Winslet"],
    },
    {
        "name": "Avatar",
        "year": 2009,
        "time": 162,
        "imdb": 7.9,
        "votes": 1_400_000,
        "price": "11.49",
        "description": "A marine joins the natives of a distant moon.",
        "certification": "PG-13",
        "genres": ["Sci-Fi", "Action"],
        "directors": ["James Cameron"],
        "stars": ["Sam Worthington"],
    },
]


async def create_sample_movies(
    db: AsyncSession,
) -> tuple[dict[str, Movie], dict[str, Genre]]:
    """Insert SAMPLE_MOVIES in the listed order; return movies and genres by name."""
    certifications: dict[str, Certification] = {}
    genres: dict[str, Genre] = {}
    directors: dict[str, Director] = {}
    stars: dict[str, Star] = {}

    def get(cache: dict, model, name: str):
        if name not in cache:
            cache[name] = model(name=name)
        return cache[name]

    movies = []
    for row in SAMPLE_MOVIES:
        movies.append(
            Movie(
                name=row["name"],
                year=row["year"],
                time=row["time"],
                imdb=row["imdb"],
                votes=row["votes"],
                price=Decimal(row["price"]),
                description=row["description"],
                certification=get(certifications, Certification, row["certification"]),
                genres=[get(genres, Genre, name) for name in row["genres"]],
                directors=[get(directors, Director, name) for name in row["directors"]],
                stars=[get(stars, Star, name) for name in row["stars"]],
            )
        )

    db.add_all(movies)
    await db.commit()
    return {movie.name: movie for movie in movies}, genres
