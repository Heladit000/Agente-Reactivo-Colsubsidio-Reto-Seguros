import asyncio

from src.db.connection import close_pool, create_pool, init_db


async def _check():
    pool = await create_pool()
    await init_db(pool)
    db_name = await pool.fetchval("SELECT current_database()")
    user_name = await pool.fetchval("SELECT current_user")
    print(f"Connected to '{db_name}' as '{user_name}'")
    await close_pool()


asyncio.run(_check())
