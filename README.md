# Online Cinema

[![Tests](https://github.com/MykolaLozanDevelopment/online-cinema/actions/workflows/tests.yml/badge.svg)](https://github.com/MykolaLozanDevelopment/online-cinema/actions/workflows/tests.yml)

Online cinema platform built with FastAPI. The project is developed feature by feature
(one branch and one pull request per feature).

## Stack

FastAPI, SQLAlchemy 2 (async), PostgreSQL, Alembic, Celery + Redis, Poetry,
Docker Compose, pytest.

## Implemented features

| Feature | Branch |
|---------|--------|
| Registration, activation, resending activation token, periodic cleanup of expired tokens | `feature/accounts-registration-activation` |
| Login, refresh, logout (JWT), current user | `feature/accounts-jwt-auth` |
| Change password, forgot and reset password | `feature/accounts-password-management` |
| User groups, admin actions (change group, manual activation) | `feature/accounts-user-groups` |
| Movie catalog: pagination, search, filters, sorting, details, genres | `feature/movies-catalog` |
| Favorites, likes and dislikes, ratings (1-10) | `feature/movies-favorites-likes` |
| Shopping cart: view, add, remove, clear, moderator view | `feature/shopping-cart` |
| Orders: place from cart, history, cancel, staff list with filters, manual payment | `feature/orders` |

## Pull requests

| Part | Pull request |
|------|--------------|
| Infrastructure: Poetry, Dockerfile, Docker Compose | [#1](https://github.com/MykolaLozanDevelopment/online-cinema/pull/1) |
| 1. Registration, activation, expired token cleanup | [#2](https://github.com/MykolaLozanDevelopment/online-cinema/pull/2) |
| 2. JWT: login, refresh, logout, current user | [#3](https://github.com/MykolaLozanDevelopment/online-cinema/pull/3) |
| 3. Change, forgot and reset password | [#4](https://github.com/MykolaLozanDevelopment/online-cinema/pull/4) |
| 4. User groups, admin endpoints | [#5](https://github.com/MykolaLozanDevelopment/online-cinema/pull/5) |
| 5. Movie catalog: search, filters, sorting, details, genres | [#6](https://github.com/MykolaLozanDevelopment/online-cinema/pull/6) |
| 6. Favorites, likes and dislikes, ratings | [#7](https://github.com/MykolaLozanDevelopment/online-cinema/pull/7) |
| 7. Shopping cart | [#8](https://github.com/MykolaLozanDevelopment/online-cinema/pull/8) |
| 8. Orders | [#9](https://github.com/MykolaLozanDevelopment/online-cinema/pull/9) |
| Swagger descriptions, OpenAPI checks, CI | [#10](https://github.com/MykolaLozanDevelopment/online-cinema/pull/10) |
| Protected API documentation | [#11](https://github.com/MykolaLozanDevelopment/online-cinema/pull/11) |
| Fix: orders protected from concurrent requests | [#13](https://github.com/MykolaLozanDevelopment/online-cinema/pull/13) |

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

| Service | URL |
|---------|-----|
| API | http://127.0.0.1:8000 |
| Swagger UI | http://127.0.0.1:8000/docs |
| MailHog (all outgoing emails) | http://127.0.0.1:8025 |

Apply database migrations (from the host, the database is available on `localhost`):

```bash
POSTGRES_HOST=localhost poetry run alembic upgrade head
```

## API documentation

The API is documented with OpenAPI 3 (Swagger):

| Page | URL |
|------|-----|
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |
| OpenAPI schema (JSON) | http://127.0.0.1:8000/openapi.json |

The documentation pages are protected with HTTP Basic authentication. The login and password are
set by `DOCS_USERNAME` and `DOCS_PASSWORD` in `.env`. `.env.example` contains demo values
(`docs` / `docs_demo_pass`); change them for any real deployment. API endpoints themselves are not
affected: they use JWT tokens as described below.

Every endpoint has a summary, a description of its parameters and behaviour, and the list of
responses with their status codes. Endpoints are grouped by tags.

To try protected endpoints in Swagger UI: log in with `POST /accounts/login/`, click **Authorize**
and paste the `access_token`.

`tests/test_openapi.py` checks that every endpoint is documented, that every endpoint outside a
short list of public ones requires a token and documents `401`, and that admin endpoints document `403`.

## Running tests

Tests use a separate database `online_cinema_test` in the same PostgreSQL container.

```bash
docker compose up -d db
docker compose exec db psql -U cinema -d online_cinema -c "CREATE DATABASE online_cinema_test;"
poetry install
poetry run pytest
```

Test coverage:

```bash
poetry run pytest --cov=src --cov-report=term-missing
poetry run pytest --cov=src --cov-report=html   # report in htmlcov/index.html
```

## Accounts API

### `POST /accounts/register/`

Registers a new user.

- Creates an **inactive** account in the `USER` group.
- Creates an activation token valid for **24 hours** and sends it by email.
- Email is case-insensitive and must be unique.
- The password must contain at least 8 characters, a lowercase letter,
  an uppercase letter, a digit and a special character.

Request body:

```json
{ "email": "user@example.com", "password": "Str0ng!Pass" }
```

| Status | Meaning |
|--------|---------|
| 201 | User created. Returns `id`, `email`, `is_active` (`false`). |
| 409 | A user with this email already exists. |
| 422 | Invalid email or weak password. |

### `POST /accounts/activate/`

Activates an account with the token from the email.

- The token can be used once and is deleted after successful activation.
- An expired or wrong token is rejected.

Request body:

```json
{ "email": "user@example.com", "token": "<token from email>" }
```

| Status | Meaning |
|--------|---------|
| 200 | Account activated. |
| 400 | Invalid or expired token, unknown email, or the account is already active. |

### `POST /accounts/resend-activation/`

Sends a new activation token (valid for another 24 hours).

- If the account exists and is not active, the old token is replaced with a new one.
- The response is always the same, so it does not reveal which emails are registered.

Request body:

```json
{ "email": "user@example.com" }
```

| Status | Meaning |
|--------|---------|
| 200 | Always returned for a valid email format. |
| 422 | Invalid email format. |

### `POST /accounts/login/`

Logs in and returns a pair of JWT tokens.

- The account must be activated.
- Returns an **access** token (valid for 15 minutes) and a **refresh** token (valid for 7 days).
- The refresh token is stored on the server, so it can be revoked by logout.
- Wrong email and wrong password give the same `401` response.

Request body:

```json
{ "email": "user@example.com", "password": "Str0ng!Pass" }
```

| Status | Meaning |
|--------|---------|
| 200 | Returns `access_token`, `refresh_token`, `token_type` (`bearer`). |
| 401 | Invalid email or password. |
| 403 | The account is not activated. |
| 422 | Invalid email format. |

### `POST /accounts/refresh/`

Returns a new access token for a valid refresh token.

- The refresh token must be valid, not expired and not revoked by logout.
- The user must still be active.
- The refresh token itself stays the same and can be used again.

Request body:

```json
{ "refresh_token": "<refresh token from login>" }
```

| Status | Meaning |
|--------|---------|
| 200 | Returns a new `access_token`. |
| 401 | Invalid, expired or revoked refresh token. |

### `POST /accounts/logout/`

Revokes a refresh token.

- Deletes the given refresh token from the server; it can no longer be used on `/accounts/refresh/`.
- Other sessions of the same user keep working.
- Repeating the request with the same valid token is safe.
- Already issued access tokens stay valid until they expire (15 minutes).

Request body:

```json
{ "refresh_token": "<refresh token from login>" }
```

| Status | Meaning |
|--------|---------|
| 200 | Refresh token revoked. |
| 401 | Invalid or expired refresh token. |

### `GET /accounts/me/`

Returns the current user. Requires the header `Authorization: Bearer <access_token>`.

| Status | Meaning |
|--------|---------|
| 200 | Returns `id`, `email`, `is_active`, `group`. |
| 401 | Missing, invalid or expired access token, or the account is not active. |

In Swagger UI click **Authorize**, paste the `access_token` from login, and all protected endpoints will use it.

### `POST /accounts/change-password/`

Changes the password when the old one is known. Requires `Authorization: Bearer <access_token>`.

- The new password must meet the complexity rules and differ from the old one.
- All refresh tokens of the user are revoked: every device has to log in again.
- Already issued access tokens stay valid until they expire (15 minutes).

Request body:

```json
{ "old_password": "Str0ng!Pass", "new_password": "N3w!Passw0rd" }
```

| Status | Meaning |
|--------|---------|
| 200 | Password changed. |
| 400 | The old password is incorrect, or the new one equals the old one. |
| 401 | Missing, invalid or expired access token. |
| 422 | The new password is too weak. |

### `POST /accounts/forgot-password/`

Sends a password reset email.

- Works only for active accounts; a token valid for **1 hour** is sent by email.
- A new request replaces the previous token.
- The response is always the same, so it does not reveal which emails are registered.

Request body:

```json
{ "email": "user@example.com" }
```

| Status | Meaning |
|--------|---------|
| 200 | Always returned for a valid email format. |
| 422 | Invalid email format. |

### `POST /accounts/reset-password/`

Sets a new password with the token from the reset email, without the old password.

- The token can be used once and is valid for 1 hour.
- All refresh tokens of the user are revoked.

Request body:

```json
{ "email": "user@example.com", "token": "<token from email>", "new_password": "N3w!Passw0rd" }
```

| Status | Meaning |
|--------|---------|
| 200 | Password reset. |
| 400 | Invalid or expired token, or unknown email. |
| 422 | The new password is too weak. |

### User groups

| Group | Access |
|-------|--------|
| `USER` | Basic user interface. |
| `MODERATOR` | Everything a user can do, plus content management (movies, sales). |
| `ADMIN` | Everything a moderator can do, plus managing users and groups. |

Groups inherit permissions: a higher group can do everything a lower one can.
Protected endpoints use the `require_group(<minimum group>)` dependency;
insufficient rights give `403`.

### First administrator

New users always get the `USER` group. The first administrator is created from the command line
(an existing user with this email is promoted and activated instead):

```bash
POSTGRES_HOST=localhost poetry run python -m src.scripts.create_admin admin@example.com 'Adm1n!Passw0rd'
```

### `PATCH /admin/users/{user_id}/group/`

Moves a user to another group. **Administrators only.**

- An administrator cannot change their own group.

Request body:

```json
{ "group": "MODERATOR" }
```

| Status | Meaning |
|--------|---------|
| 200 | Returns the user with the new group. |
| 400 | An administrator tried to change their own group. |
| 401 | Missing, invalid or expired access token. |
| 403 | The caller is not an administrator. |
| 404 | User not found. |
| 422 | Unknown group name. |

### `POST /admin/users/{user_id}/activate/`

Activates an account manually, without the activation token. **Administrators only.**
The pending activation token is removed.

| Status | Meaning |
|--------|---------|
| 200 | Returns the activated user. |
| 400 | The account is already active. |
| 401 | Missing, invalid or expired access token. |
| 403 | The caller is not an administrator. |
| 404 | User not found. |

### `GET /movies/`

Browse the movie catalog. Public, no token needed. All parameters are optional and can be combined.

| Parameter | Description |
|-----------|-------------|
| `page` | Page number, starting from 1 (default 1). |
| `per_page` | Movies per page, 1-20 (default 10). |
| `search` | Case-insensitive search in title, description, actors and directors. |
| `year` | Release year. |
| `min_imdb`, `max_imdb` | IMDb rating range, 0-10. |
| `genre_id` | Only movies of this genre. |
| `sort_by` | `name`, `year`, `imdb`, `price` or `votes` (popularity). |
| `order` | `asc` or `desc` (default `desc`). |

Without `sort_by`, the most recently added movies come first. A page beyond the last one returns an empty list.

Example: `GET /movies/?search=nolan&min_imdb=8.5&sort_by=imdb&per_page=5`

| Status | Meaning |
|--------|---------|
| 200 | Returns `items`, `page`, `per_page`, `total_items`, `total_pages`. |
| 422 | Invalid parameter (for example `per_page=50` or an unknown `sort_by`). |

### `GET /movies/{movie_id}/`

Returns the full description of a movie: certification, genres, directors, stars,
IMDb rating and votes, optional `meta_score` and `gross`, and the price.

| Status | Meaning |
|--------|---------|
| 200 | Movie details. |
| 404 | Movie not found. |
| 422 | Invalid id. |

### `GET /genres/`

Returns all genres ordered by name, each with `movies_count` (genres without movies have 0).
To show the movies of a genre, use `GET /movies/?genre_id=<id>`.

### Demo data

Fill the catalog with 12 demo movies (safe to run several times, existing movies are skipped):

```bash
POSTGRES_HOST=localhost poetry run python -m src.scripts.seed_movies
```

### Favorites

All favorites endpoints require `Authorization: Bearer <access_token>`.

**`PUT /movies/{movie_id}/favorite/`** adds a movie to your favorites. Repeating the request is safe.

**`DELETE /movies/{movie_id}/favorite/`** removes a movie from your favorites. Safe to repeat.

**`GET /movies/favorites/`** lists your favorite movies. It supports the same parameters as
`GET /movies/` (`page`, `per_page`, `search`, `year`, `min_imdb`, `max_imdb`, `genre_id`,
`sort_by`, `order`). Without `sort_by`, the most recently added favorites come first.

| Status | Meaning |
|--------|---------|
| 200 | Success. |
| 401 | Missing, invalid or expired access token. |
| 404 | Movie not found (`PUT` and `DELETE`). |
| 422 | Invalid movie id or query parameter. |

### Likes and dislikes

Requires `Authorization: Bearer <access_token>`. A user has one reaction per movie.

**`PUT /movies/{movie_id}/reaction/`** sets your reaction. A new reaction replaces the previous one.

```json
{ "reaction": "like" }
```

`reaction` is `like` or `dislike`.

**`DELETE /movies/{movie_id}/reaction/`** removes your reaction. Safe to repeat.

Both return the current totals:

```json
{ "likes": 2, "dislikes": 1, "my_reaction": "like" }
```

| Status | Meaning |
|--------|---------|
| 200 | Success. |
| 401 | Missing, invalid or expired access token. |
| 404 | Movie not found. |
| 422 | Unknown reaction. |

### Ratings

Requires `Authorization: Bearer <access_token>`. A user has one rating per movie.

**`PUT /movies/{movie_id}/rating/`** sets your rating, a whole number from 1 to 10.
A new rating replaces the previous one.

```json
{ "rating": 8 }
```

**`DELETE /movies/{movie_id}/rating/`** removes your rating. Safe to repeat.

Both return the current statistics:

```json
{ "average_rating": 7.7, "ratings_count": 3, "my_rating": 8 }
```

`average_rating` is rounded to one decimal place and is `null` when nobody has rated the movie.

| Status | Meaning |
|--------|---------|
| 200 | Success. |
| 401 | Missing, invalid or expired access token. |
| 404 | Movie not found. |
| 422 | The rating is not a whole number from 1 to 10. |

`GET /movies/{movie_id}/` also returns `likes_count`, `dislikes_count`,
`average_rating` and `ratings_count`.

### Shopping cart

All cart endpoints require `Authorization: Bearer <access_token>`. Every user has one cart,
created when the first movie is added. A movie can be in a cart only once.

**`GET /cart/`** shows the cart: for every movie its `movie_id`, `name`, `year`, `price`, `genres`
and `added_at`, plus `total_items` and `total_price`. An empty cart gives an empty list.

**`POST /cart/items/`** adds a movie and returns the updated cart.

```json
{ "movie_id": 1 }
```

**`DELETE /cart/items/{movie_id}/`** removes a movie from the cart and returns the updated cart.

**`DELETE /cart/`** removes all movies from the cart. Safe to repeat.

| Status | Meaning |
|--------|---------|
| 200 | Success (`GET`, `DELETE`). |
| 201 | Movie added (`POST /cart/items/`). |
| 401 | Missing, invalid or expired access token. |
| 404 | Movie not found (`POST`), or the movie is not in the cart (`DELETE`). |
| 409 | The movie is already in the cart, or has already been purchased. |
| 422 | Invalid movie id. |

### `GET /admin/users/{user_id}/cart/`

Shows the cart of a user, for analysis or troubleshooting. **Moderators and administrators only.**
The cart is not changed; a user without a cart gives an empty list.

| Status | Meaning |
|--------|---------|
| 200 | The cart of the user. |
| 401 | Missing, invalid or expired access token. |
| 403 | The caller is not a moderator or an administrator. |
| 404 | User not found. |
| 422 | Invalid user id. |

### Orders

Order endpoints require `Authorization: Bearer <access_token>`. An order has the status
`pending` (placed, not paid), `paid` or `canceled`. Every item stores the price the movie had
when the order was placed (`price_at_order`), so later price changes do not affect the history.

**`POST /orders/`** places an order from the cart.

- The total is calculated from the current prices.
- Movies the user has already purchased are left out and listed in `excluded_movies`.
- The cart stays unchanged until the order is paid.
- Parallel requests are safe: the cart is locked while the order is created, so only one order is created and the other requests get `409`.

| Status | Meaning |
|--------|---------|
| 201 | Order created (status `pending`). |
| 400 | The cart is empty, or all its movies have already been purchased. |
| 401 | Missing, invalid or expired access token. |
| 409 | A movie is already in another pending order of the user. |

**`GET /orders/`** lists your orders, the newest first (`page`, `per_page`, optional `status`).

**`GET /orders/{order_id}/`** shows one of your orders. Orders of other users give `404`.

**`POST /orders/{order_id}/cancel/`** cancels a `pending` order. A paid order can only be canceled
via a refund request, so it gives `400`, as does an already canceled one. Canceling and paying lock the order row, so when both requests arrive at the same moment, only one of them succeeds.

### `GET /admin/orders/`

Lists orders of all users, the newest first. **Moderators and administrators only.**
All parameters are optional and can be combined.

| Parameter | Description |
|-----------|-------------|
| `user_id` | Orders of one user. |
| `status` | `pending`, `paid` or `canceled`. |
| `created_from`, `created_to` | Dates `YYYY-MM-DD` (UTC), both days are included. |
| `page`, `per_page` | Pagination (`per_page` 1-20). |

Every order also contains `user_id` and `user_email`. Invalid values give `422`.

### `POST /admin/orders/{order_id}/pay/`

Marks a `pending` order as `paid`. **Administrators only.** The ordered movies are removed from
the cart of the order's owner, and they can no longer be added to the cart again (`409`).

| Status | Meaning |
|--------|---------|
| 200 | The paid order. |
| 400 | The order is already paid or canceled. |
| 403 | The caller is not an administrator. |
| 404 | Order not found. |

### Scope of the payment part

Payments through Stripe (webhooks, confirmation emails, refunds, a payment history) are not
implemented in this project. `POST /admin/orders/{order_id}/pay/` replaces the payment
gateway, so that the order workflow can be checked end to end.

### Periodic task

Celery beat runs `accounts.delete_expired_activation_tokens` **every hour**.
It deletes expired activation tokens (users are kept; an inactive user can request
a new token via `/accounts/resend-activation/`).

Manual run:

```bash
docker compose exec celery_worker celery -A src.celery_app.celery_app call accounts.delete_expired_activation_tokens
```

## Project structure


```
src/
  accounts/      models, schemas, router, services, tasks, email, security
  celery_app.py  Celery app and beat schedule
  config.py      settings from environment
  database.py    async engine and session
  main.py        FastAPI app
migrations/      Alembic migrations
tests/           pytest tests
```
