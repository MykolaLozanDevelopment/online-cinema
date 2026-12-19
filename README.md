# Online Cinema

Online cinema platform built with FastAPI. The project is developed feature by feature
(one branch and one pull request per feature).

## Stack

FastAPI, SQLAlchemy 2 (async), PostgreSQL, Alembic, Celery + Redis, Poetry,
Docker Compose, pytest.

## Implemented features

| Feature | Branch |
|---------|--------|
| Registration, activation, resending activation token, periodic cleanup of expired tokens | `feature/accounts-registration-activation` |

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
