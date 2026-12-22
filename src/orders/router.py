from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.database import get_db
from src.orders.schemas import ExcludedMovie, OrderCreatedResponse
from src.orders.services import create_order_from_cart, load_order, to_response

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.post(
    "/",
    response_model=OrderCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Place an order from the cart",
    description=(
        "Creates an order with status `pending` from the movies in the cart of the "
        "authenticated user. The total is calculated from the current prices, and "
        "the price of every movie is stored in the order.\n\n"
        "- Movies the user has already purchased are left out and listed in "
        "`excluded_movies`.\n"
        "- The cart stays unchanged until the order is paid.\n"
        "- A pending order can be canceled before payment."
    ),
    responses={
        400: {
            "description": (
                "The cart is empty, or all its movies have already been purchased."
            )
        },
        401: {"description": "Missing, invalid or expired access token."},
        409: {"description": "A movie is already in another pending order."},
    },
)
async def create_order(
    user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
) -> OrderCreatedResponse:
    order, excluded = await create_order_from_cart(db, user.id)
    loaded = await load_order(db, order.id)

    return OrderCreatedResponse(
        **to_response(loaded).model_dump(),
        excluded_movies=[
            ExcludedMovie(
                movie_id=movie.id,
                name=movie.name,
                reason="The movie has already been purchased.",
            )
            for movie in excluded
        ],
    )
