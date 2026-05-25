"""Create tables and optional seed data (CLI / one-off container task)."""

from __future__ import annotations

import asyncio

from config.settings import Settings
from database.db import close_pool, create_pool, init_db, seed_db


async def amain() -> None:
    settings = Settings()
    pool = await create_pool(settings.database_url)
    try:
        await init_db(pool)
        await seed_db(pool)
    finally:
        await close_pool(pool)


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
