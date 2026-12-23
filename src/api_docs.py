"""Texts shown in Swagger UI (`/docs`) and ReDoc (`/redoc`)."""

API_DESCRIPTION = """
Online cinema platform: accounts, movie catalog, favorites, cart and orders.

## Getting started

1. Register with `POST /accounts/register/` and activate the account with the token
   from the email (`POST /accounts/activate/`). In development, emails are caught
   by MailHog at http://127.0.0.1:8025.
2. Log in with `POST /accounts/login/` and copy the `access_token`.
3. Click **Authorize** (top right) and paste the token. After that, all protected
   endpoints use it automatically.

The access token lives 15 minutes; use `POST /accounts/refresh/` with the refresh
token to get a new one.

## User groups

`USER` can use the shop. `MODERATOR` can additionally view carts and all orders.
`ADMIN` can do everything a moderator can and also manage users and mark orders
as paid. Endpoints state which group they require.

## Errors

Errors are returned as JSON with a `detail` field: `400` and `409` for rule
violations, `401` for a missing or invalid token, `403` for insufficient rights,
`404` for missing objects and `422` for invalid input.

## Payments

Stripe is not integrated. `POST /admin/orders/{order_id}/pay/` marks an order as
paid and replaces the payment gateway.
"""

OPENAPI_TAGS = [
    {
        "name": "Service",
        "description": "Service endpoints, for example the health check.",
    },
    {
        "name": "Accounts",
        "description": (
            "Registration, activation, login with JWT tokens, password management "
            "and the current user."
        ),
    },
    {
        "name": "Movies",
        "description": (
            "Public movie catalog with pagination, search, filters and sorting, "
            "movie details and genres."
        ),
    },
    {
        "name": "Favorites",
        "description": "Favorite movies of the authenticated user.",
    },
    {
        "name": "Reactions",
        "description": "Likes and dislikes of movies (one reaction per user and movie).",
    },
    {
        "name": "Ratings",
        "description": "Ratings of movies on a 10-point scale (one per user and movie).",
    },
    {
        "name": "Cart",
        "description": "The shopping cart of the authenticated user.",
    },
    {
        "name": "Orders",
        "description": "Placing orders from the cart, order history and cancelation.",
    },
    {
        "name": "Admin",
        "description": (
            "Endpoints for moderators and administrators: user groups, manual "
            "activation, carts of users, all orders and manual payment."
        ),
    },
]
