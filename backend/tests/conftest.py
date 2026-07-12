import asyncio
import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import models.sql
import routers.build
from main import app
from models.sql import AsyncSessionLocal, Base

DATABASE_URL = "sqlite+aiosqlite:///test_poe2_builder.db"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session", autouse=True)
async def db_engine():
    engine = create_async_engine(DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    import services.ggg

    test_sm = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    models.sql.AsyncSessionLocal = test_sm
    routers.build.AsyncSessionLocal = test_sm
    services.ggg.AsyncSessionLocal = test_sm

    yield engine
    await engine.dispose()
    if os.path.exists("test_poe2_builder.db"):
        os.remove("test_poe2_builder.db")


@pytest.fixture
async def db_session(db_engine):
    session_maker = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_maker() as session:
        yield session


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
