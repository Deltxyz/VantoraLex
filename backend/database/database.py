import asyncpg
from decouple import config

POSTGRES_URL = config("POSTGRES_URL")
db_pool: asyncpg.Pool = None

async def init_db():
    global db_pool
    db_pool = await asyncpg.create_pool(POSTGRES_URL)

async def close_db():
    await db_pool.close()

async def get_db():
    async with db_pool.acquire() as conn:
        yield conn