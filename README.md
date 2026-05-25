# Spendly — Expense Tracker

Spendly is a **FastAPI** app with **async** request handlers, **asyncpg** + **PostgreSQL**, and **server-rendered Jinja** templates. It provides **session auth**, a **dashboard** with optional year/month filters, and **full CRUD** for expenses (INR).

## Prerequisites

- [uv](https://docs.astral.sh/uv/)
- [Docker](https://docs.docker.com/get-docker/) (for PostgreSQL and optional full stack)

## Run with Docker Compose (app + database)

From the project root:

```bash
docker compose up --build
```

- **API / UI:** http://localhost:8000  
- **PostgreSQL:** `localhost:5432` (user/password/db: `spendly` / `spendly` / `spendly`)

The **web** service runs **uvicorn with `--reload`**: Python and template changes on your machine are picked up automatically (no `docker compose down` / restart). The project directory is bind-mounted into the container; the container’s `.venv` stays on a named volume so host mounts do not overwrite installed packages.

If you change **`pyproject.toml`** / **`uv.lock`**, rebuild once: `docker compose up --build`.

Set a non-default session secret:

```bash
SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" docker compose up --build
```

On first start, the app **lifespan** creates tables (`init_db`) and runs **seed** data when not in `TESTING` mode (demo user skipped if users already exist).

## Local development (uv + Postgres)

1. Start only the database:

```bash
docker compose up -d db
```

2. Install and run the app (uses `DATABASE_URL` from `.env` or defaults to local `spendly` DB):

```bash
uv sync
cp .env.example .env   # edit DATABASE_URL / SECRET_KEY as needed
uv run uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 .

### Optional: init / seed via script

```bash
uv run python scripts/init_db.py
```

## Tests

Tests require a running PostgreSQL instance (same credentials as `docker compose` or override with `TEST_DATABASE_URL`).

```bash
docker compose up -d db
uv run pytest tests/ -v
```

- Default test DSN: `postgresql://spendly:spendly@127.0.0.1:5432/spendly` (tables are truncated between tests; cookies cleared to avoid stale sessions).
- Override: `export TEST_DATABASE_URL=postgresql://user:pass@host:5432/dbname`

## Security notes

- Set **`SECRET_KEY`** (or `FLASK_SECRET_KEY` for backward compatibility in `.env`) for signed sessions in production.
- Passwords use **Werkzeug (scrypt)** hashes.
- HTML forms use **CSRF** tokens (`skip_csrf` is enabled only in tests).

## Layout

| Path | Purpose |
|------|---------|
| `docker-compose.yml`, `Dockerfile` | Postgres + web service |
| `pyproject.toml`, `uv.lock` | Dependencies ([uv](https://docs.astral.sh/uv/)) |
| `app.py` | FastAPI app, routes, middleware, lifespan |
| `config/settings.py` | `pydantic-settings` (`DATABASE_URL`, `SECRET_KEY`, …) |
| `database/db.py` | asyncpg pool helpers, `init_db`, `seed_db` |
| `rendering.py` | Jinja2 `TemplateResponse`, flashes, `url_for` helper |
| `scripts/init_db.py` | CLI init + seed |
| `templates/`, `static/` | UI |
| `tests/` | Pytest + Starlette `TestClient` |
