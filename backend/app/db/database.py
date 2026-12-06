from pathlib import Path
from typing import AsyncIterator

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

engine = create_async_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
redis_client = Redis.from_url(settings.redis_url, decode_responses=True)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def initialize_database() -> None:
    sql = Path(__file__).with_name("init.sql").read_text(encoding="utf-8")
    async with engine.begin() as connection:
        for statement in sql.split(";"):
            if statement.strip():
                await connection.exec_driver_sql(statement)
