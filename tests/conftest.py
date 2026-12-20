"""Pytest configuration and async fixtures for testing."""

from collections.abc import AsyncGenerator
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.core.database import get_async_session
from app.main import app
from app.models import Base


@pytest_asyncio.fixture(scope="session")
async def test_engine() -> AsyncGenerator[AsyncEngine, None]:
    """Provide session-scoped async engine with automatic schema creation."""
    engine = create_async_engine(
        settings.async_test_database_url,
        poolclass=NullPool,
        future=True,
    )
    # Check database connectivity and ensure schema
    try:
        async with engine.connect() as conn:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            await conn.commit()
            await conn.run_sync(Base.metadata.create_all)
            await conn.commit()
    except Exception as exc:
        pytest.skip(f"PostgreSQL test database not accessible at {settings.async_test_database_url}: {exc}")

    yield engine

    try:
        async with engine.connect() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.commit()
    except Exception:
        pass
    await engine.dispose()


@pytest_asyncio.fixture
async def async_session(test_engine: AsyncEngine) -> AsyncGenerator[AsyncSession, None]:
    """Provide isolated transactional AsyncSession with automatic rollback per test."""
    async with test_engine.connect() as connection:
        trans = await connection.begin()
        session_factory = async_sessionmaker(
            bind=connection,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            join_transaction_mode="create_savepoint",
        )
        async with session_factory() as session:
            yield session

        await trans.rollback()


@pytest_asyncio.fixture
async def async_client(async_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired to the transactional test AsyncSession."""

    async def _override_get_async_session() -> AsyncGenerator[AsyncSession, None]:
        yield async_session

    app.dependency_overrides[get_async_session] = _override_get_async_session
    transport = ASGITransport(app=app)
    try:
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
    finally:
        app.dependency_overrides.clear()
