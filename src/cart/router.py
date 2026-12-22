from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.cart.models import CartItem
from src.cart.schemas import CartAddRequest, CartResponse
from src.cart.services import get_cart, get_or_create_cart_id
from src.database import get_db
from src.movies.models import Movie

router = APIRouter(prefix="/cart", tags=["Cart"])


@router.get(
    "/",
    response_model=CartResponse,
    summary="View the cart",
    description=(
        "Returns the movies in the cart of the authenticated user: title, release "
        "year, price and genres of each movie, the number of movies and the total "
        "price. An empty cart gives an empty list."
    ),
    responses={401: {"description": "Missing, invalid or expired access token."}},
)
async def view_cart(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> CartResponse:
    return await get_cart(db, user.id)


@router.post(
    "/items/",
    response_model=CartResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a movie to the cart",
    description=(
        "Adds the movie to the cart of the authenticated user (the cart is created "
        "on the first addition) and returns the updated cart. A movie can be in "
        "the cart only once."
    ),
    responses={
        401: {"description": "Missing, invalid or expired access token."},
        404: {"description": "Movie not found."},
        409: {"description": "The movie is already in the cart."},
        422: {"description": "Invalid movie id."},
    },
)
async def add_to_cart(
    data: CartAddRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CartResponse:
    movie_exists = await db.scalar(select(Movie.id).where(Movie.id == data.movie_id))
    if movie_exists is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Movie not found."
        )

    cart_id = await get_or_create_cart_id(db, user.id)
    result = await db.execute(
        insert(CartItem)
        .values(cart_id=cart_id, movie_id=data.movie_id)
        .on_conflict_do_nothing(index_elements=[CartItem.cart_id, CartItem.movie_id])
    )
    if result.rowcount == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The movie is already in the cart.",
        )

    await db.commit()
    return await get_cart(db, user.id)
