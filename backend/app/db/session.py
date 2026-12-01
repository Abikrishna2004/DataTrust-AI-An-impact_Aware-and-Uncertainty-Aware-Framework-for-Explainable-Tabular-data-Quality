from collections.abc import AsyncGenerator, Generator
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker
from app.core.config import settings

# Determine sync database URI for migrations and sync operations
if "sqlite" in settings.SQLALCHEMY_DATABASE_URI:
    sync_database_uri = settings.SQLALCHEMY_DATABASE_URI.replace("+aiosqlite", "")
else:
    sync_database_uri = (
        f"postgresql://{settings.POSTGRES_USER}:{settings.POSTGRES_PASSWORD}@"
        f"{settings.POSTGRES_SERVER}:{settings.POSTGRES_PORT}/{settings.POSTGRES_DB}"
    )

# Async Engine for application runtime
try:
    async_engine = create_async_engine(
        settings.SQLALCHEMY_DATABASE_URI,
        echo=settings.DEBUG,
        future=True,
    )
    AsyncSessionLocal = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
except Exception:
    async_engine = None  # type: ignore[assignment]
    AsyncSessionLocal = None  # type: ignore[assignment]

# Synchronous Engine helper for Alembic and migration scripts
try:
    sync_engine = create_engine(
        sync_database_uri,
        echo=settings.DEBUG,
        future=True,
    )
    SessionLocal = sessionmaker(
        bind=sync_engine,
        autocommit=False,
        autoflush=False,
    )
except Exception:
    sync_engine = None  # type: ignore[assignment]
    SessionLocal = None  # type: ignore[assignment]


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency injection for FastAPI async DB session."""
    if AsyncSessionLocal is None:
        raise RuntimeError("AsyncSessionLocal is not initialized")
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def get_sync_db() -> Generator[Session, None, None]:
    """Dependency injection for synchronous DB operations."""
    if SessionLocal is None:
        raise RuntimeError("SessionLocal is not initialized")
    with SessionLocal() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
