# AGENTS.md — Spendly (expense-tracker)

Context for humans and coding agents (including Cursor).

## Stack

- **Web:** FastAPI (async route handlers), Starlette sessions, Jinja2 templates (`rendering.py`).
- **DB:** PostgreSQL via **asyncpg** connection pool created in app **lifespan** (`database/db.py`).
- **Config:** `pydantic-settings` in `config/settings.py` (`DATABASE_URL`, `SECRET_KEY`, `SKIP_CSRF`, `TESTING`).
- **Tooling:** **uv** (`pyproject.toml`, `uv.lock`, `.venv/`).

## Commands

| Task | Command |
|------|---------|
| DB + app (Docker, hot reload) | `docker compose up --build` — `web` uses `--reload` + bind mount |
| DB only | `docker compose up -d db` |
| Dev server | `uv run uvicorn app:app --reload --host 127.0.0.1 --port 8000` |
| Init DB + seed (CLI) | `uv run python scripts/init_db.py` |
| Tests (needs Postgres) | `uv run pytest tests/ -v` |

## Async & DB patterns

- **Pool:** `app.state.pool` — created in `lifespan`, closed on shutdown.
- **Per-request connection:** `async def db_connection(...): async with pool.acquire() as conn: yield conn` — inject with `conn: asyncpg.Connection = Depends(db_connection)` (avoid `Annotated` type aliases for `Depends`; FastAPI may treat them as query params).
- **Dates:** Pass **`datetime.date`** (or `datetime`) into asyncpg for `DATE` columns; raw ISO strings can raise `DataError`.
- **Migrations:** Schema is `CREATE TABLE IF NOT EXISTS` in `init_db()` — fine for tutorials; production should use a migration tool.

## Templates & CSRF

- `render_page()` in `rendering.py` supplies `request`, `flashes` (popped from session), `url_for` (Flask-compatible `static` + `filename=`), `csrf_token`, `current_user`, `expense_categories`.
- **CSRF:** `CSRFMiddleware` compares `csrf_token` form field to session on POST; returns **400 PlainTextResponse** on failure (do not `raise HTTPException` inside ASGI middleware unless you rely on exception wrappers).
- **Flash:** `flash(session, category, message)` — categories `success` / `error` match CSS in `base.html`.

## Tests

- **Starlette `TestClient`** drives the ASGI app (sync client over async app).
- **Truncation:** `pg8000` sync `truncate_sync()` in `tests/conftest.py` — avoids `asyncio.run()` against the asyncpg pool bound to the TestClient’s event loop.
- After truncate, **`client.cookies.clear()`** avoids stale `user_id` after users are removed.
- **`csrf_for`** parses the hidden field from HTML (works while `SKIP_CSRF=True` in default test settings).

## Do not

- Commit `.env`, `.venv/`, or production `SECRET_KEY` values.
- Point tests at a production database (truncation is destructive).

## Exploration

Prefer `Glob` / `Grep` / `Read` on this repo. Use parallel subagents only when the user asks or when many independent areas must be searched at once.
