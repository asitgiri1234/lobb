# URL Shortener API

A URL shortening service built with **FastAPI**, **PostgreSQL** and **SQLAlchemy**.

> **Status: Phase 4 — hardened.**
> Shortening and redirection work end to end, with strict input validation,
> centralised exception handling and a fully documented OpenAPI schema.
> Click analytics are not implemented yet.

---

## Tech Stack

| Layer          | Choice                          |
| -------------- | ------------------------------- |
| Web framework  | FastAPI                         |
| ASGI server    | Uvicorn                         |
| Database       | PostgreSQL                      |
| ORM            | SQLAlchemy 2.0 (typed ORM)      |
| Validation     | Pydantic v2 / pydantic-settings |
| Migrations     | Alembic                         |

---

## Project Structure

```
lobb/
├── app/
│   ├── __init__.py
│   ├── main.py            # App factory, middleware, lifespan, router wiring
│   ├── config.py          # Environment-driven settings (pydantic-settings)
│   ├── database.py        # Engine, session factory, Base, get_db dependency
│   ├── models.py          # SQLAlchemy ORM models (URL table)
│   ├── schemas.py         # Pydantic request/response schemas
│   ├── crud.py            # Database access layer
│   ├── constants.py       # Column sizes + canonical error messages
│   ├── exceptions.py      # Domain exceptions + global handlers
│   ├── utils.py           # Short code generation
│   └── routers/
│       ├── __init__.py
│       ├── health.py      # Root + health-check endpoints
│       └── urls.py        # POST /shorten, GET /{short_code}
├── migrations/
│   ├── env.py             # Alembic environment (URL + metadata from app)
│   └── versions/          # Migration scripts
├── alembic.ini
├── .env.example           # Template for local configuration
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Getting Started

### 1. Prerequisites

- Python 3.11+
- A running PostgreSQL 13+ instance

### 2. Clone and create a virtual environment

```bash
git clone https://github.com/asitgiri1234/lobb.git
cd lobb

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
# Windows
copy .env.example .env
# macOS / Linux
cp .env.example .env
```

Then edit `.env` and set your PostgreSQL credentials.

### 5. Create the database

```sql
CREATE DATABASE url_shortener;
```

### 6. Apply database migrations

```bash
alembic upgrade head
```

This creates the `urls` table. To generate a new migration after changing a
model:

```bash
alembic revision --autogenerate -m "describe your change"
```

### 7. Run the application

```bash
uvicorn app.main:app --reload
```

The API is now available at <http://127.0.0.1:8000>.

---

## Endpoints

| Method | Path       | Description                                  |
| ------ | ---------- | -------------------------------------------- |
| `GET`  | `/`        | Service status                                |
| `GET`  | `/health`  | App metadata + live database connectivity     |
| `POST` | `/shorten` | Create a short link                           |
| `GET`  | `/{short_code}` | Redirect to the original URL             |
| `GET`  | `/docs`    | Swagger UI                                    |
| `GET`  | `/redoc`   | ReDoc                                         |

**`GET /`**

```json
{
  "status": "running"
}
```

**`GET /health`**

```json
{
  "status": "ok",
  "version": "0.1.0",
  "environment": "development",
  "database": "connected"
}
```

**`POST /shorten`** → `201 Created`

Request:

```json
{
  "url": "https://example.com"
}
```

Response:

```json
{
  "short_code": "abc123",
  "short_url": "http://localhost:8000/abc123"
}
```

Status codes:

| Code  | Meaning                                          |
| ----- | ------------------------------------------------ |
| `201` | Link created                                     |
| `422` | Body missing, or `url` is not a valid absolute URL |
| `503` | No unique code could be generated after retries  |

```bash
curl -X POST http://localhost:8000/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}'
```

**`GET /{short_code}`** → `307 Temporary Redirect`

Looks the code up in PostgreSQL and redirects to the stored URL via the
`Location` header. A temporary redirect is used rather than `301` so browsers
do not cache the mapping — the link stays revocable.

| Code  | Meaning                                 |
| ----- | --------------------------------------- |
| `307` | Redirecting to the original URL         |
| `404` | No link exists for this short code      |

```bash
# Show the redirect without following it
curl -i http://localhost:8000/abc123

# Follow it to the destination
curl -L http://localhost:8000/abc123
```

> This route is a catch-all on the root path, so it is registered last. `/`,
> `/health`, `/docs` and `/openapi.json` are matched before it.

---

## Errors

Every handled failure returns the same JSON shape:

```json
{
  "detail": "Short code not found."
}
```

| Status | When                                                              |
| ------ | ----------------------------------------------------------------- |
| `404`  | The short code does not exist                                     |
| `422`  | Request body failed validation (see below)                        |
| `500`  | Unexpected internal fault — details are logged, never returned    |
| `503`  | Database unreachable, or no unique code could be generated        |

`422` responses come from FastAPI's built-in validation and carry the standard
per-field `detail` array identifying exactly which field failed and why.

### Input validation rules

| Rule                                     | Result if violated |
| ---------------------------------------- | ------------------ |
| `url` must be present                    | `422`              |
| `url` must be a valid absolute URL       | `422`              |
| `url` scheme must be `http` or `https`   | `422`              |
| `url` must be ≤ 2048 characters          | `422`              |
| No unrecognised fields in the body       | `422`              |

The 2048-character limit matches the `urls.original_url` column exactly — both
read the same constant from `app/constants.py`, so validation can never drift
from what the database can store.

---

## Environment Variables

| Variable            | Default          | Description                                        |
| ------------------- | ---------------- | -------------------------------------------------- |
| `PROJECT_NAME`      | `URL Shortener API` | Title shown in OpenAPI docs                     |
| `VERSION`           | `0.1.0`          | Application version                                |
| `ENVIRONMENT`       | `development`    | Deployment environment name                        |
| `DEBUG`             | `True`           | Enables verbose logging                            |
| `BASE_URL`          | `http://localhost:8000` | Origin used to build the returned `short_url` |
| `SHORT_CODE_LENGTH` | `7`              | Generated code length (validated to 6–8)           |
| `SHORT_CODE_MAX_ATTEMPTS` | `5`        | Retries if a generated code is already taken       |
| `POSTGRES_USER`     | `postgres`       | Database user                                      |
| `POSTGRES_PASSWORD` | `postgres`       | Database password                                  |
| `POSTGRES_HOST`     | `localhost`      | Database host                                      |
| `POSTGRES_PORT`     | `5432`           | Database port                                      |
| `POSTGRES_DB`       | `url_shortener`  | Database name                                      |
| `DATABASE_URL`      | *(unset)*        | Full connection string; overrides the values above |
| `DB_ECHO`           | `False`          | Log every SQL statement                            |
| `DB_POOL_SIZE`      | `5`              | Connection pool size                               |
| `DB_MAX_OVERFLOW`   | `10`             | Extra connections allowed beyond the pool          |

Secrets live only in `.env`, which is git-ignored. `.env.example` is the
committed template.

---

## Roadmap

- [x] **Phase 1** — Project scaffold, configuration, database connection, root endpoint
- [x] **Phase 2** — URL model, Alembic migration, `POST /shorten`
- [x] **Phase 3** — Redirect endpoint (`GET /{short_code}`)
- [x] **Phase 4** — Validation, exception handling, response models, API docs
- [ ] **Phase 5** — Analytics (click tracking)
- [ ] **Phase 6** — Tests, Docker, deployment
