import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.db import models  # noqa: F401  (регистрация таблиц)
from app.db.base import Base
from app.db.models import Service, ServiceCategory, User
from app.main import create_dispatcher
from app.services.seed import seed_all


@pytest.fixture(scope="session")
def dispatcher():
    return create_dispatcher()


@pytest_asyncio.fixture
async def env(tmp_path, monkeypatch):
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{(tmp_path / 'bot.db').as_posix()}"
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)

    monkeypatch.setattr("app.middlewares.SessionLocal", maker)
    monkeypatch.setattr(settings, "throttle_seconds", 0.0)
    monkeypatch.setattr(settings, "admin_ids", "900")
    monkeypatch.setattr(settings, "admin_chat_id", None)

    async with maker() as session:
        await seed_all(session)
        await session.commit()
        service_id = await session.scalar(select(Service.id).order_by(Service.id))
        category_id = await session.scalar(
            select(ServiceCategory.id).order_by(ServiceCategory.id)
        )
        service_title = await session.scalar(
            select(Service.title).where(Service.id == service_id)
        )

    yield maker, int(service_id), int(category_id), service_title
    await engine.dispose()


@pytest_asyncio.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    maker = async_sessionmaker(engine, expire_on_commit=False)
    async with maker() as db_session:
        yield db_session
    await engine.dispose()


@pytest_asyncio.fixture
async def user(session):
    model = User(tg_id=1001, username="tester", first_name="Иван")
    session.add(model)
    await session.flush()
    return model


@pytest_asyncio.fixture
async def second_user(session):
    model = User(tg_id=1002, username="second", first_name="Пётр")
    session.add(model)
    await session.flush()
    return model
