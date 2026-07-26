from pathlib import Path

import asyncpg

from src.config import config

_pool: asyncpg.Pool | None = None


async def create_pool() -> asyncpg.Pool:
    global _pool
    _pool = await asyncpg.create_pool(
        dsn=config.database_url,
        min_size=2,
        max_size=10,
    )
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await create_pool()
    return _pool


async def init_db(pool: asyncpg.Pool | None = None) -> None:
    if pool is None:
        pool = await get_pool()
    schema_path = Path(__file__).parent / "schema.sql"
    with open(schema_path) as f:  # noqa: ASYNC230
        sql = f.read()
    async with pool.acquire() as conn:
        await conn.execute(sql)
