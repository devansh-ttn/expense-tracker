"""Async PostgreSQL pool, schema, and seed helpers for Spendly."""

from __future__ import annotations

from datetime import date

import asyncpg
from werkzeug.security import generate_password_hash

POOL_MIN = 1
POOL_MAX = 10


async def create_pool(database_url: str) -> asyncpg.Pool:
    return await asyncpg.create_pool(
        database_url,
        min_size=POOL_MIN,
        max_size=POOL_MAX,
        statement_cache_size=0,  # safer with PgBouncer transaction mode if used later
    )


async def close_pool(pool: asyncpg.Pool | None) -> None:
    if pool is not None:
        await pool.close()


async def init_db(pool: asyncpg.Pool) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                email VARCHAR(320) NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                name TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id BIGSERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                amount NUMERIC(12, 2) NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                spent_at DATE NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            );

            CREATE INDEX IF NOT EXISTS idx_expenses_user_spent
                ON expenses (user_id, spent_at DESC);
            """
        )


async def seed_db(pool: asyncpg.Pool) -> None:
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT COUNT(*)::int AS c FROM users")
        if row and row["c"] > 0:
            return

        password_hash = generate_password_hash("password123", method="scrypt")
        uid = await conn.fetchval(
            """
            INSERT INTO users (email, password_hash, name)
            VALUES ($1, $2, $3)
            RETURNING id
            """,
            "demo@spendly.local",
            password_hash,
            "Demo User",
        )
        samples = [
            (4500.0, "Bills", "Rent / utilities", date(2026, 3, 1)),
            (3200.0, "Food", "Groceries + dining", date(2026, 3, 5)),
            (2050.0, "Health", "Pharmacy", date(2026, 3, 8)),
            (1800.0, "Transport", "Fuel + metro", date(2026, 3, 12)),
        ]
        await conn.executemany(
            """
            INSERT INTO expenses (user_id, amount, category, description, spent_at)
            VALUES ($1, $2, $3, $4, $5)
            """,
            [(uid, a, c, d, s) for a, c, d, s in samples],
        )


async def truncate_all(pool: asyncpg.Pool) -> None:
    """Clear all rows (used by scripts / optional tooling)."""
    async with pool.acquire() as conn:
        await conn.execute("TRUNCATE TABLE users RESTART IDENTITY CASCADE")
