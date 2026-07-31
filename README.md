# URL Shortener API

A production-shaped URL shortening service built with **FastAPI**, **PostgreSQL**
and **SQLAlchemy 2.0**.

Submit a long URL, get back a short code; visit the short code, get redirected.
The project is deliberately small in surface area but complete in the parts that
matter for real deployment: typed configuration, database migrations, strict
input validation, centralised error handling and a fully documented OpenAPI
schema.

> A companion document, **[PROJECT_EXPLANATION.md](PROJECT_EXPLANATION.md)**,
> covers the architecture, database design and the reasoning behind each
> technology choice.

---

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Folder Structure](#folder-structure)
- [Installation](#installation)
- [PostgreSQL Setup](#postgresql-setup)
- [Environment Variables](#environment-variables)
- [Running the Project](#running-the-project)
- [API Reference](#api-reference)
- [Error Handling](#error-handling)
- [Future Improvements](#future-improvements)

---

## Features

- **Create short links** — `POST /shorten` accepts an absolute URL and returns a
  unique short code plus the full short URL.
- **Redirect** — `GET /{short_code}` resolves a code and issues a `307` redirect
  to the original address.
- **Cryptographically random codes** — base62 codes drawn from the OS secure RNG,
  so they cannot be guessed or enumerated from links you have already seen.
- **Race-safe uniqueness** — a unique database index is the sole arbiter of
  collisions, with bounded retries. Correct under concurrent workers.
- **Strict input validation** — scheme, format and length are all enforced at the
  edge, against the same constants the database columns are built from.
- **Consistent errors** — every handled failure returns `{"detail": "..."}`.
  Stack traces and SQL never reach the client.
- **Health probes** — a dependency-free liveness endpoint and a readiness
  endpoint that reports live database connectivity.
- **Versioned schema** — Alembic migrations, with no credentials in the config.
- **Self-documenting** — Swagger UI and ReDoc generated from typed schemas.

---

## Tech Stack

| Layer         | Choice                    | Why                                                       |
| ------------- | ------------------------- | --------------------------------------------------------- |
| Web framework | FastAPI                   | Async-capable, validation and OpenAPI from type hints      |
| ASGI server   | Uvicorn                   | Standard production ASGI server                            |
| Database      | PostgreSQL 13+            | Reliable unique constraints under concurrency              |
| ORM           | SQLAlchemy 2.0            | Typed `Mapped[...]` ORM, explicit session control          |
| Validation    | Pydantic v2               | One schema drives parsing, validation and documentation    |
| Settings      | pydantic-settings         | Environment config validated at startup                    |
| Migrations    | Alembic                   | Reviewable, versioned schema changes                       |
| Driver        | psycopg2-binary           | Mature, widely deployed PostgreSQL driver                  |

---

## Folder Structure

```
lobb/
├── app/
│   ├── __init__.py
│   ├── main.py            # App factory, middleware, lifespan, router wiring
│   ├── config.py          # Environment-driven settings (pydantic-settings)
│   ├── constants.py       # Column sizes + canonical error messages
│   ├── database.py        # Engine, session factory, Base, get_db dependency
│   ├── models.py          # SQLAlchemy ORM models (URL)
│   ├── schemas.py         # Pydantic request/response schemas
│   ├── crud.py            # Database access layer
│   ├── exceptions.py      # Domain exceptions + global handlers
│   ├── utils.py           # Short code generation
│   └── routers/
│       ├── __init__.py
│       ├── health.py      # GET /, GET /health
│       └── urls.py        # POST /shorten, GET /{short_code}
├── migrations/
│   ├── env.py             # Alembic environment (URL + metadata from app)
│   ├── script.py.mako
│   └── versions/          # Migration scripts
├── alembic.ini
├── .env.example           # Template for local configuration
├── .gitignore
├── requirements.txt
├── PROJECT_EXPLANATION.md
└── README.md
```

Each module has one job: `config` reads the environment, `database` owns the
engine and session, `models` describes tables, `schemas` describes the wire
format, `crud` runs queries, `routers` map HTTP to those pieces, and
`exceptions` turns failures into responses.

---

## Installation

### Prerequisites

- Python 3.11 or newer
- PostgreSQL 13 or newer, running and reachable

### Steps

```bash
git clone https://github.com/asitgiri1234/lobb.git
cd lobb
```

Create and activate a virtual environment:

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## PostgreSQL Setup

Create the database (and, optionally, a dedicated role):

```sql
CREATE DATABASE url_shortener;

-- Optional: a dedicated user rather than the postgres superuser
CREATE USER url_shortener_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE url_shortener TO url_shortener_user;
```

From a shell, the equivalent one-liner is:

```bash
createdb -U postgres url_shortener
```

Then apply the migrations to create the `urls` table:

```bash
alembic upgrade head
```

Verify it worked:

```bash
psql -U postgres -d url_shortener -c "\d urls"
```

You should see `id`, `original_url`, `short_code` and `created_at`, plus a
unique index on `short_code`.

---

## Environment Variables

Copy the template and edit it:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

`.env` is git-ignored and must never be committed. `.env.example` is the
committed template and contains placeholder values only.

| Variable                  | Default                 | Description                                             |
| ------------------------- | ----------------------- | ------------------------------------------------------- |
| `PROJECT_NAME`            | `URL Shortener API`     | Title shown in the OpenAPI docs                         |
| `VERSION`                 | `0.1.0`                 | Application version, reported by `/health`              |
| `ENVIRONMENT`             | `development`           | Deployment environment name                             |
| `DEBUG`                   | `True`                  | Enables verbose (DEBUG-level) logging                   |
| `BASE_URL`                | `http://localhost:8000` | Public origin used to build the returned `short_url`    |
| `SHORT_CODE_LENGTH`       | `7`                     | Length of generated codes; validated to be 6–8          |
| `SHORT_CODE_MAX_ATTEMPTS` | `5`                     | Retries if a generated code is already taken            |
| `POSTGRES_USER`           | `postgres`              | Database user                                           |
| `POSTGRES_PASSWORD`       | `postgres`              | Database password                                       |
| `POSTGRES_HOST`           | `localhost`             | Database host                                           |
| `POSTGRES_PORT`           | `5432`                  | Database port                                           |
| `POSTGRES_DB`             | `url_shortener`         | Database name                                           |
| `DATABASE_URL`            | *(unset)*               | Full connection string; overrides the five values above |
| `DB_ECHO`                 | `False`                 | Log every SQL statement                                 |
| `DB_POOL_SIZE`            | `5`                     | Connection pool size                                    |
| `DB_MAX_OVERFLOW`         | `10`                    | Extra connections allowed beyond the pool               |
| `DB_POOL_PRE_PING`        | `True`                  | Test pooled connections before use                      |

Settings are validated at startup, so a malformed value fails immediately with a
clear message rather than surfacing as a confusing runtime error.

**Deployment note:** `BASE_URL` must be set to your real public origin in
production, otherwise returned links will still point at `localhost`.

---

## Running the Project

```bash
uvicorn app.main:app --reload
```

| URL                            | What                        |
| ------------------------------ | --------------------------- |
| http://127.0.0.1:8000          | API root                    |
| http://127.0.0.1:8000/docs     | Swagger UI (interactive)    |
| http://127.0.0.1:8000/redoc    | ReDoc                       |

For production, drop `--reload` and run multiple workers:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

---

## API Reference

### `GET /` — service status

```bash
curl http://localhost:8000/
```

```json
{
  "status": "running"
}
```

### `GET /health` — health check

```bash
curl http://localhost:8000/health
```

```json
{
  "status": "ok",
  "version": "0.1.0",
  "environment": "development",
  "database": "connected"
}
```

Always returns `200`. The `database` field carries the verdict (`connected` or
`disconnected`), so a monitor can tell "the app is down" apart from "the app is
up but its database is not".

### `POST /shorten` — create a short link

```bash
curl -X POST http://localhost:8000/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

Request:

```json
{
  "url": "https://example.com"
}
```

Response — `201 Created`:

```json
{
  "short_code": "fb4qGCk",
  "short_url": "http://localhost:8000/fb4qGCk"
}
```

| Status | Meaning                                                        |
| ------ | -------------------------------------------------------------- |
| `201`  | Link created                                                    |
| `422`  | Body malformed, or `url` failed validation                      |
| `503`  | Database unreachable, or no unique code could be generated      |

Each call creates a new link: shortening the same URL twice returns two
different codes.

### `GET /{short_code}` — redirect

```bash
# Inspect the redirect without following it
curl -i http://localhost:8000/fb4qGCk

# Follow it to the destination
curl -L http://localhost:8000/fb4qGCk
```

Response — `307 Temporary Redirect`:

```http
HTTP/1.1 307 Temporary Redirect
location: https://example.com/
```

| Status | Meaning                             |
| ------ | ----------------------------------- |
| `307`  | Redirecting to the original URL     |
| `404`  | No link exists for this short code  |
| `503`  | Database unreachable                |

A temporary redirect is used rather than `301` so browsers do not cache the
mapping: the link stays revocable, and every visit continues to reach the
service.

> This route is a catch-all on the root path and is therefore registered last.
> `/`, `/health`, `/docs` and `/openapi.json` are matched before it.

---

## Error Handling

Every handled failure returns the same JSON shape:

```json
{
  "detail": "Short code not found."
}
```

| Status | When                                                            |
| ------ | ---------------------------------------------------------------- |
| `404`  | The short code does not exist                                    |
| `422`  | Request validation failed                                        |
| `500`  | Unexpected internal fault — logged in full, never returned        |
| `503`  | Database unreachable, or no unique code could be generated       |

`422` responses use FastAPI's standard per-field `detail` array, which names
exactly which field failed and why:

```json
{
  "detail": [
    {
      "type": "url_scheme",
      "loc": ["body", "url"],
      "msg": "URL scheme should be 'http' or 'https'"
    }
  ]
}
```

### Input validation rules

| Rule                                    | Violation |
| --------------------------------------- | --------- |
| `url` must be present                   | `422`     |
| `url` must be a valid absolute URL      | `422`     |
| `url` scheme must be `http` or `https`  | `422`     |
| `url` must be at most 2048 characters   | `422`     |
| No unrecognised fields in the body      | `422`     |

The 2048-character limit matches the `urls.original_url` column exactly — both
read the same constant from `app/constants.py`, so validation can never drift
from what the database can store.

---

## Future Improvements

**Functionality**
- Click analytics: a `clicks` table recording timestamp, referrer and user agent
- Custom aliases (`POST /shorten` with a user-supplied code)
- Link expiry (`expires_at`) and soft deletion
- Optional deduplication so an identical URL reuses its existing code
- Pagination endpoint for listing created links

**Production hardening**
- Rate limiting on `POST /shorten` to prevent abuse
- API keys or JWT authentication, with links owned by a user
- Redis cache in front of code lookups — the hottest read path
- Blocklist for malicious destinations; reject self-referential URLs that would
  otherwise create a redirect loop
- Explicit CORS origins instead of the current permissive default

**Engineering**
- `pytest` suite with a disposable test database and CI on pull requests
- Dockerfile and `docker-compose.yml` bundling the app with PostgreSQL
- Pre-commit hooks running `ruff` and `mypy`
- Structured JSON logging with request IDs
- Switch the primary key to a non-sequential type if row counts become sensitive
