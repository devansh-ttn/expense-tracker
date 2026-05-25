"""Pytest fixtures: shared FastAPI app + TestClient + PostgreSQL cleanup."""

from __future__ import annotations

import os
import re
from urllib.parse import urlparse

import pg8000
import pytest
from starlette.testclient import TestClient

from app import create_app
from config.settings import Settings

DEFAULT_TEST_DB = "postgresql://spendly:spendly@127.0.0.1:5432/spendly"


def truncate_sync(database_url: str) -> None:
    """Clear tables using a sync driver (avoids asyncio loop mismatch with TestClient + asyncpg)."""
    u = urlparse(database_url)
    port = u.port or 5432
    dbname = (u.path or "/").lstrip("/") or "postgres"
    conn = pg8000.connect(
        host=u.hostname or "localhost",
        port=port,
        user=u.username or "postgres",
        password=u.password or "",
        database=dbname,
    )
    try:
        cur = conn.cursor()
        cur.execute("TRUNCATE TABLE users RESTART IDENTITY CASCADE")
        conn.commit()
    finally:
        conn.close()


@pytest.fixture(scope="session")
def client():
    database_url = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DB)
    settings = Settings(
        database_url=database_url,
        secret_key="test-secret-key",
        skip_csrf=True,
        testing=True,
    )
    application = create_app(settings)
    with TestClient(application) as c:
        truncate_sync(database_url)
        c.cookies.clear()
        yield c


@pytest.fixture(scope="session")
def app(client):
    return client.app


@pytest.fixture(autouse=True)
def _truncate_tables(client: TestClient):
    database_url = client.app.state.settings.database_url
    yield
    truncate_sync(database_url)
    client.cookies.clear()


def csrf_for(client: TestClient, path: str) -> str:
    """GET `path` and read the CSRF hidden input from the HTML."""
    response = client.get(path)
    response.raise_for_status()
    match = re.search(r'name="csrf_token"\s+value="([^"]+)"', response.text)
    if not match:
        raise RuntimeError(f"csrf_token not found in response for {path}")
    return match.group(1)
