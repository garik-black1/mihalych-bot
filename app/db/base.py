from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    pass


engine = create_async_engine(
    settings.db_url,
    echo=False,
    pool_pre_ping=True,
    connect_args=settings.db_connect_args,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


async def init_db() -> None:
    from app.db import models  # noqa: F401  (регистрация таблиц)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def session_scope() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
