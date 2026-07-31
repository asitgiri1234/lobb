# URL Shortener API

A URL shortening service built with **FastAPI**, **PostgreSQL** and **SQLAlchemy**.

> **Status: Phase 2 — shortening implemented.**
> Configuration, database wiring, the `urls` table and `POST /shorten` are in
> place. Redirection (`GET /{short_code}`) is not implemented yet.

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
│   ├── utils.py           # Short code generation
│   └── routers/
│       ├── __init__.py
│       ├── health.py      # Root + health-check endpoints
│       └── urls.py        # POST /shorten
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
- [ ] **Phase 3** — Redirect endpoint (`GET /{short_code}`)
- [ ] **Phase 4** — Analytics (click tracking)
- [ ] **Phase 5** — Tests, Docker, deployment
