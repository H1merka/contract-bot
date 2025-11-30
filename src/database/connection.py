"""
Database Connection Manager

Manages SQLite database connections using async SQLAlchemy.
"""

import logging
from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncEngine
)

from src.config import settings
from src.database.models import Base

logger = logging.getLogger(__name__)

# Global engine and session factory
_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """
    Get or create async SQLAlchemy engine.

    Returns:
        AsyncEngine instance for SQLite database
    """
    global _engine

    if _engine is None:
        # Ensure database directory exists
        db_path = Path(settings.DATABASE_PATH)
        db_path.parent.mkdir(parents=True, exist_ok=True)

        # Create async engine
        database_url = settings.get_database_url()
        _engine = create_async_engine(
            database_url,
            echo=False,  # Set to True for SQL query logging
            future=True,
            pool_pre_ping=True,  # Verify connections before using
        )
        logger.info(f"Database engine created: {database_url}")

    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """
    Get or create async session factory.

    Returns:
        Session factory for creating database sessions
    """
    global _async_session_factory

    if _async_session_factory is None:
        engine = get_engine()
        _async_session_factory = async_sessionmaker(
            engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
        logger.debug("Session factory created")

    return _async_session_factory


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Get async database session.

    Usage:
        async with get_session() as session:
            # Use session for database operations
            pass

    Or with dependency injection:
        async for session in get_session():
            # Use session
            pass

    Yields:
        AsyncSession instance
    """
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"Session error, rolling back: {e}")
            raise
        finally:
            await session.close()


async def init_database() -> None:
    """
    Initialize database by creating all tables.

    This should be called once during application startup.
    Safe to call multiple times - will not recreate existing tables.
    """
    engine = get_engine()

    async with engine.begin() as conn:
        # Create all tables defined in Base metadata
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database initialized successfully")


async def close_database() -> None:
    """
    Close database connections and dispose of engine.

    Should be called during application shutdown.
    """
    global _engine, _async_session_factory

    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _async_session_factory = None
        logger.info("Database connections closed")


async def reset_database() -> None:
    """
    Drop and recreate all tables.

    ⚠️ WARNING: This will DELETE ALL DATA in the database!
    Use only for testing or admin /reset command.
    """
    engine = get_engine()

    async with engine.begin() as conn:
        # Drop all tables
        await conn.run_sync(Base.metadata.drop_all)
        logger.warning("All database tables dropped")

        # Recreate all tables
        await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables recreated")
