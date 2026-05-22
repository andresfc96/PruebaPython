import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.infrastructure.database import Database
from src.infrastructure.orm import Base


@pytest_asyncio.fixture
async def database() -> Database:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    db = Database.__new__(Database)
    db._engine = engine
    db._session_factory = session_factory

    yield db

    await engine.dispose()
