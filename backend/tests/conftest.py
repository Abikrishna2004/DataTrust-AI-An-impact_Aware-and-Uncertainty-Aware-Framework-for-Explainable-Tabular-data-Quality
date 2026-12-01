from collections.abc import AsyncGenerator
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.session import get_async_db
from app.main import app
from app.models.base import Base


@pytest.fixture
async def test_async_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide isolated async SQLite in-memory database session."""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
async def client(test_async_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Async test client with overridden async db dependency."""
    async def override_get_async_db() -> AsyncGenerator[AsyncSession, None]:
        yield test_async_session

    app.dependency_overrides[get_async_db] = override_get_async_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
