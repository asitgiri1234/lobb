# Project Explanation

Design notes for the URL Shortener API: how it is put together, why it is put
together that way, and what was assumed along the way.

For installation and usage, see **[README.md](README.md)**.

---

## Table of Contents

- [Architecture](#architecture)
- [Database Design](#database-design)
- [API Design](#api-design)
- [Why FastAPI](#why-fastapi)
- [Why PostgreSQL](#why-postgresql)
- [Assumptions Made](#assumptions-made)

---

## Architecture

The application is a single FastAPI service in front of PostgreSQL, organised in
layers. Each layer knows only about the one beneath it.

```
        HTTP request
             │
             ▼
   ┌───────────────────┐
   │   routers/        │  HTTP concerns only: status codes, path/body binding
   └─────────┬─────────┘
             │
   ┌─────────▼─────────┐
   │   schemas.py      │  Validate input, shape output (Pydantic)
   └─────────┬─────────┘
             │
   ┌─────────▼─────────┐
   │   crud.py         │  Queries and transactions
   └─────────┬─────────┘
             │
   ┌─────────▼─────────┐
   │   models.py       │  Table definitions (SQLAlchemy ORM)
   └─────────┬─────────┘
             │
   ┌─────────▼─────────┐
   │   database.py     │  Engine, session factory, get_db dependency
   └─────────┬─────────┘
             │
        PostgreSQL

   Cross-cutting: config.py (settings) · constants.py (shared values and
   messages) · exceptions.py (failure → response) · utils.py (code generation)
```

### Why layered this way

**Routers stay thin.** A handler binds input, calls one `crud` function and
returns a schema. It contains no SQL and no error plumbing. `shorten_url` is
about ten lines because everything else lives where it belongs.

**Schemas are separate from models.** The ORM model describes what PostgreSQL
stores; the Pydantic schema describes what clients send and receive. Keeping
them apart means the wire format can change without a migration, and a column
added to the table is never accidentally exposed. `ShortenResponse` returns
`short_code` and `short_url` — not `id` or `created_at` — because that is the
contract, independent of what the row happens to hold.

**Failures are translated in exactly one place.** Business code raises plain
Python exceptions (`ShortCodeNotFoundError`) that carry no HTTP knowledge. The
handlers in `exceptions.py` decide that this means `404`. Changing that status
is a one-line edit, and no router needs to know.

This also draws a hard security line: the global handlers log the real
exception — driver messages, SQL, stack traces — and return only a generic
message. A database fault becomes `503 {"detail": "The service is temporarily
unable to reach its database. Please try again."}` while the operator gets the
full traceback in the logs.

### Application lifecycle

`create_app()` is a factory rather than a module-level app object, so tests can
build isolated instances with overridden settings. A `lifespan` handler probes
the database once at boot and logs the result.

That probe **logs a warning rather than crashing**. This is deliberate: `GET /`
must answer `{"status": "running"}` regardless of database state, and a
container that hard-exits when its database is still starting will crash-loop
through an orchestrator's restart policy. `/health` is the endpoint that reports
whether the database is actually reachable.

### Request lifecycle

`get_db()` yields a session per request, rolls back if the request raised, and
always closes. A failed request can therefore never return a dirty connection to
the pool. `pool_pre_ping` tests a pooled connection before handing it out, which
avoids the classic "server closed the connection unexpectedly" error after an
idle period.

---

## Database Design

One table, deliberately.

### `urls`

| Column         | Type                       | Constraints                    |
| -------------- | -------------------------- | ------------------------------ |
| `id`           | `INTEGER`                  | Primary key, auto-increment    |
| `original_url` | `VARCHAR(2048)`            | Not null                       |
| `short_code`   | `VARCHAR(16)`              | Not null, **unique**, indexed  |
| `created_at`   | `TIMESTAMP WITH TIME ZONE` | Not null, defaults to `now()`  |

### The decisions behind it

**`short_code` is uniquely indexed.** This is the single most important line in
the schema, and it does two jobs. It makes the redirect lookup an index seek
rather than a table scan — that is the hot path, hit on every visit to every
link. And it makes the uniqueness guarantee real: the constraint is enforced by
PostgreSQL, not by application logic that could be raced.

That constraint is what allows the **insert-and-retry** strategy in `crud.py`:

```python
for attempt in range(1, MAX_ATTEMPTS + 1):
    url = URL(original_url=..., short_code=generate_short_code(LENGTH))
    db.add(url)
    try:
        db.commit()
    except IntegrityError:      # the unique index rejected it
        db.rollback()
        continue                # try a fresh code
    return url
```

The obvious alternative — `SELECT` to check whether a code is free, then
`INSERT` — has a race window in which two concurrent requests both see the same
code as free and one fails anyway. Letting the database arbitrate is correct no
matter how many workers are running.

**`created_at` uses `server_default=func.now()`** so PostgreSQL sets the
timestamp, not the application server. Timestamps stay consistent across
multiple app instances whose clocks may differ. It is timezone-aware
(`TIMESTAMPTZ`) because storing naive local times is a bug waiting for the first
deployment in another region.

**Column widths are shared constants.** `MAX_URL_LENGTH` lives in
`app/constants.py` and is imported by both `models.py` and `schemas.py`. This
closed a real bug: Pydantic's stock `HttpUrl` permits 2083 characters while the
column holds 2048, so a URL in that gap passed validation and then failed
mid-`INSERT` as an unhandled `500`. Sharing the constant makes that class of
drift impossible.

**`VARCHAR(16)` for a 7-character code** leaves room to raise
`SHORT_CODE_LENGTH` without a migration.

**Schema changes go through Alembic.** `migrations/env.py` pulls the connection
URL and metadata from the application's own settings, so migrations can never
run against a different database than the app, and `alembic.ini` holds no
credentials.

---

## API Design

RESTful, with the semantics doing real work rather than defaulting to `200` for
everything.

| Endpoint             | Method | Success | Purpose                          |
| -------------------- | ------ | ------- | -------------------------------- |
| `/`                  | GET    | `200`   | Liveness                         |
| `/health`            | GET    | `200`   | Readiness + database check       |
| `/shorten`           | POST   | `201`   | Create a link                    |
| `/{short_code}`      | GET    | `307`   | Resolve and redirect             |

### Status codes chosen on purpose

**`201 Created`, not `200 OK`,** for `POST /shorten` — a new resource is created
on every call, and `201` says so.

**`307 Temporary Redirect`, not `301 Moved Permanently`.** This is the decision
most worth explaining. A `301` is cached by browsers, often indefinitely; after
one visit the browser stops asking the server at all. That would make links
impossible to revoke or repoint, and would make click analytics structurally
impossible because repeat visits never arrive. `307` keeps every click flowing
through the service. `307` over `302` because it preserves the request method
precisely.

**`404`, not `422`, for an unknown code.** The redirect route deliberately has
no regex constraint on the path parameter. Adding one would make a malformed
code return `422`, but from a visitor's perspective a broken link is simply not
found. Anything unresolvable returns `404`. The route does skip the database
query for codes longer than the column can hold — the same `404`, without a
pointless round trip.

**`503`, not `500`, for a database outage** — it is a transient condition and
the client should retry.

### Route ordering

`GET /{short_code}` is a catch-all on the root path: it matches `/health`,
`/docs`, and every other single-segment path. FastAPI resolves routes in
registration order, first match wins, so `main.py` includes the health router
before the URL router, and FastAPI registers the docs routes at construction
time. This constraint is easy to break accidentally, so it is commented at the
route definition.

### Consistent error contract

Every handled failure returns `{"detail": "..."}`. Messages live in
`constants.py` rather than at each raise site, so the same failure produces
identical wording everywhere, and the full set of client-visible strings can be
reviewed in one file.

One deliberate exception: `422` validation errors keep FastAPI's structured
`detail` array. Collapsing it into a single string would look tidier but would
throw away the information about *which* field failed — a bad trade for
clients.

### Self-documenting

Every endpoint declares a summary, description, response model and per-status
documentation, so `/docs` describes the failure modes too, rather than leaving
clients to discover them by trial and error.

---

## Why FastAPI

**One declaration does three jobs.** A Pydantic schema is simultaneously the
parser, the validator and the OpenAPI documentation. In Flask or Django REST
Framework these tend to drift apart; here `ShortenRequest` cannot be validated
one way and documented another, because they are the same object.

**Validation at the edge.** Declaring `url: ShortenableUrl` means a malformed
URL is rejected before any application code runs. No manual checking, no
half-validated data reaching the database layer.

**Type hints are the framework's interface.** Dependencies, request bodies and
responses are all expressed as annotations, which means static analysis and
editor tooling work on the API surface itself.

**Dependency injection that suits request-scoped resources.** `Depends(get_db)`
gives each request a session with guaranteed cleanup, and can be overridden
wholesale in tests.

**Documentation for free.** Swagger UI and ReDoc are generated from the code, so
they cannot go stale.

**Performance headroom.** ASGI-based and among the fastest Python frameworks.
This service is I/O-bound on a single indexed lookup — exactly the shape that
benefits when the async path is needed later.

*Considered and rejected:* Django REST Framework brings an ORM, admin and auth
this project does not need. Flask would require assembling validation,
serialisation and documentation from separate libraries and keeping them in
sync.

---

## Why PostgreSQL

**Unique constraints that hold under concurrency.** The entire collision
strategy depends on the database rejecting a duplicate `short_code`
atomically. PostgreSQL's unique index does this correctly under any number of
concurrent writers. This is the load-bearing reason.

**Real transactional DDL.** A failed migration rolls back cleanly instead of
leaving the schema half-applied.

**Correct timestamp handling.** `TIMESTAMPTZ` stores an unambiguous instant,
which matters as soon as the service runs anywhere but one machine in one
timezone.

**Indexing that scales.** B-tree lookups on `short_code` stay fast as the table
grows, and PostgreSQL offers partial and covering indexes when analytics arrive.

**Room to grow.** Click analytics need an efficient foreign-key join;
`JSONB` is available for flexible per-click metadata without a schema change.

*Considered and rejected:* SQLite is excellent for local development but its
write locking makes it unsuitable for concurrent writes. A key–value store like
Redis fits the lookup pattern well and would make a good *cache* in front of
this table, but as the system of record it gives up durable relational
guarantees and the joins analytics will need.

---

## Assumptions Made

These were not specified in the requirements. Each was a judgment call, and each
is easy to revisit.

**Duplicate URLs get separate codes.** Shortening the same URL twice returns two
different codes. Deduplication would make the endpoint idempotent, but it also
means two users share a link — which becomes wrong the moment per-user analytics
or deletion exists. Kept simple; noted as a future option.

**URLs are stored normalised.** Pydantic's `HttpUrl` normalises
`https://example.com` to `https://example.com/`. The trailing slash is standard
normalisation and redirects identically, so the normalised form is stored rather
than adding code to preserve the raw input.

**Only `http` and `https` are accepted.** Other schemes are rejected. Beyond
being sensible for a URL shortener, storing a `javascript:` URL and later
redirecting to it is an XSS vector.

**Links do not expire and cannot be deleted.** No lifecycle was specified, so
links are permanent. `expires_at` and soft deletion are listed as future work.

**The service is public and unauthenticated.** No auth was requested. This means
anyone can create links, so rate limiting is the first thing to add before a
real deployment.

**Redirect analytics are out of scope.** Click tracking was explicitly excluded.
The `307` choice was made specifically to keep that door open.

**A 7-character code is the right default.** Base62 over 7 characters is roughly
3.5 trillion combinations, so collisions are vanishingly rare and the retry loop
is a safety net rather than a hot path. Configurable between 6 and 8, with the
bound enforced by the settings model.

**Sequential integer primary keys are acceptable.** `id` is not exposed by the
API — only `short_code` is — so the enumeration concern does not apply to
clients. If row counts ever become commercially sensitive, switching to a
non-sequential key is a contained change.

**Deployment sets `BASE_URL`.** The default points at `localhost:8000`. Nothing
detects a wrong value, so a production deployment that forgets to set it will
return links pointing at localhost. This is documented in the README as a
deployment note.
