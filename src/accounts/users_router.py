from fastapi import APIRouter, Depends

from src.accounts.dependencies import get_current_user
from src.accounts.models import User
from src.accounts.schemas import CurrentUserResponse

router = APIRouter(prefix="/accounts", tags=["Accounts"])


@router.get(
    "/me/",
    response_model=CurrentUserResponse,
    summary="Get the current user",
    description=(
        "Returns the user authenticated by the access token passed in the "
        "`Authorization: Bearer <access_token>` header."
    ),
    responses={
        401: {
            "description": (
                "Missing, invalid or expired access token, "
                "or the account is not active."
            )
        }
    },
)
async def get_me(user: User = Depends(get_current_user)) -> CurrentUserResponse:
    return CurrentUserResponse(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        group=user.group.name.value,
    )
