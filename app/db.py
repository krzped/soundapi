import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

DATABASE_URL = os.environ["DATABASE_URL"]
# dev i prod: mysql+aiomysql://user:pass@<zewnętrzny-host>:3306/db_soundapi?charset=utf8mb4

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_recycle=3600,
)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)

# sync engine — używany wyłącznie przez skrypty CLI (np. create_client.py)
_sync_url = DATABASE_URL.replace("+aiomysql", "+pymysql").replace("+aiosqlite", "")
_sync_engine = create_engine(_sync_url, pool_pre_ping=True, pool_recycle=1800)
_sync_session_factory = sessionmaker(_sync_engine)


def get_sync_session() -> Session:
    return _sync_session_factory()


async def get_db() -> AsyncSession:
    async with async_session_factory() as session:
        yield session
