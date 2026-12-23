from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db_session
from app.main import create_app


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    """Return Settings instance configured for testing."""
    return get_settings()


@pytest.fixture(scope="session")
def _test_schema_synced() -> dict[str, bool]:
    """Track whether test DB schema has been refreshed once for this pytest session."""
    return {"synced": False}


@pytest.fixture
async def db_engine(
    test_settings: Settings,
    _test_schema_synced: dict[str, bool],
) -> AsyncGenerator[AsyncEngine, None]:
    """Provide an isolated async engine targeting the dedicated test database."""
    engine = create_async_engine(
        test_settings.test_database_url,
        poolclass=NullPool,
        echo=False,
    )
    async with engine.begin() as conn:
        if not _test_schema_synced["synced"]:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
            _test_schema_synced["synced"] = True
    try:
        yield engine
    finally:
        await engine.dispose()


@pytest.fixture
async def db_session(db_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Provide a clean AsyncSession with all tables truncated before each test."""
    session_factory = async_sessionmaker(
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    table_names = ", ".join(f'"{table.name}"' for table in reversed(Base.metadata.sorted_tables))
    async with db_engine.begin() as conn:
        if table_names:
            await conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))

    async with session_factory() as session:
        yield session


@pytest.fixture
async def client(db_engine: AsyncEngine) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired to FastAPI and backed by the clean test database."""
    session_factory = async_sessionmaker(
        bind=db_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    table_names = ", ".join(f'"{table.name}"' for table in reversed(Base.metadata.sorted_tables))
    async with db_engine.begin() as conn:
        if table_names:
            await conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))

    fastapi_app = create_app()

    async def override_get_db_session() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    fastapi_app.dependency_overrides[get_db_session] = override_get_db_session

    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client

    fastapi_app.dependency_overrides.clear()
