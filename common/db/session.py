# app/db/session.py
import os
import logging
from typing import Dict
from contextlib import asynccontextmanager, contextmanager

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from common.db.config             import get_db_config, GlobalCache
from common.utils.config_settings import get_settings

# Set up logging
logger = logging.getLogger(__name__)

# Global variables for async
_async_engine = None
_async_session_factory = None

# Global variables for sync
_sync_engine = None
_sync_session_factory = None

def get_connection_url(config: Dict[str, str], is_async: bool = True) -> str:
    """Generate database connection URL.

    For local development (RUN_LOCAL=True) the app connects to the localhost
    port opened by connect.sh (SSM port-forwarding tunnel) — no SSL needed.
    For all other environments it targets the RDS Proxy endpoint with SSL/TLS.
    """
    settings = get_settings()
    dialect = "postgresql+asyncpg" if is_async else "postgresql"

    if settings.RUN_LOCAL:
        host = "127.0.0.1"
        port = str(settings.LOCAL_DB_PORT)
        logger.info(f"Using local SSM tunnel connection on {host}:{port}")
        return f"{dialect}://{config['username']}:{config['password']}@{host}:{port}/{config['database']}"

    # Production/staging: direct RDS Proxy with mandatory TLS
    host = config["host"]
    port = config["port"]
    ssl_param = "ssl=require" if is_async else "sslmode=require"
    logger.debug("Using direct RDS Proxy connection with SSL/TLS")
    return f"{dialect}://{config['username']}:{config['password']}@{host}:{port}/{config['database']}?{ssl_param}"


# =============================================================================
# ASYNC DATABASE FUNCTIONS
# =============================================================================

def init_db_engine(force_renew: bool = False) -> None:
    """Initialize database engines for async connections"""
    global _async_engine, _async_session_factory
    
    # Only initialize if engines don't exist
    if not force_renew and _async_engine is not None and _async_session_factory is not None:
        return
    
    # Get database configuration
    db_config = get_db_config()
    
    try:
        # Create asynchronous engine with production-optimized settings
        async_url = get_connection_url(db_config, is_async=True)
        _async_engine = create_async_engine(
            async_url,
            **GlobalCache.DB_POOL_CONFIG,
            echo=False
        )
        
        # Create session factory
        _async_session_factory = sessionmaker(
            class_=AsyncSession,
            autocommit=False,
            autoflush=False,
            bind=_async_engine,
            expire_on_commit=False
        )
        
        logger.info("Database engine and session factory initialized successfully")
    
    except Exception as e:
        logger.error(f"Failed to initialize database engine: {str(e)}")
        raise


async def get_async_db() -> AsyncSession:
    """Get asynchronous database session for FastAPI dependency injection"""
    # Initialize database engine if not already initialized
    if _async_engine is None or _async_session_factory is None:
        init_db_engine()
    
    # Create async database session
    db = _async_session_factory()
    try:
        yield db
        # Commit any pending transactions
        if db.in_transaction():
            await db.commit()
    except Exception:
        # Rollback on error
        if db.in_transaction():
            await db.rollback()
        raise
    finally:
        await db.close()


@asynccontextmanager
async def get_async_session():
    """
    Async context manager to get a database session
    
    Example usage:
    async with get_async_session() as session:
        result = await session.execute(query)
        await session.commit()
    """
    # Initialize database engine if not already initialized
    if _async_engine is None or _async_session_factory is None:
        init_db_engine()
    
    # Create async database session
    session = _async_session_factory()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


@asynccontextmanager
async def get_fresh_async_session():
    """
    Async context manager to get a database session
    
    Example usage:
    async with get_fresh_async_session() as session:
        result = await session.execute(query)
        await session.commit()
    """
    # Initialize database engine if not already initialized
    if _async_engine is None or _async_session_factory is None:
        init_db_engine()

    # Create async database session
    session = _async_session_factory()
    try:
        yield session
    except Exception:
        if session.in_transaction():
            await session.rollback()
        raise
    finally:
        await session.close()


# =============================================================================
# SYNC DATABASE FUNCTIONS
# =============================================================================

def init_sync_db_engine() -> None:
    """Initialize database engines for synchronous connections"""
    global _sync_engine, _sync_session_factory
    
    # Only initialize if engines don't exist
    if _sync_engine is not None and _sync_session_factory is not None:
        return
    
    # Get database configuration
    db_config = get_db_config()
    
    try:
        # Create synchronous engine with production-optimized settings
        sync_url = get_connection_url(db_config, is_async=False)
        _sync_engine = create_engine(
            sync_url,
            pool_size=GlobalCache.DB_POOL_CONFIG['pool_size'],
            max_overflow=GlobalCache.DB_POOL_CONFIG['max_overflow'],
            pool_timeout=GlobalCache.DB_POOL_CONFIG['pool_timeout'],
            pool_recycle=GlobalCache.DB_POOL_CONFIG['pool_recycle'],
            pool_pre_ping=GlobalCache.DB_POOL_CONFIG['pool_pre_ping'],
            echo=False
        )
        
        # Create session factory
        _sync_session_factory = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=_sync_engine
        )
        
        logger.info("Synchronous database engine and session factory initialized successfully")
    
    except Exception as e:
        logger.error(f"Failed to initialize synchronous database engine: {str(e)}")
        raise


def get_sync_db_connection():
    """Get synchronous database connection"""
    # Initialize database engine if not already initialized
    if _sync_engine is None:
        init_sync_db_engine()
    
    return _sync_engine.connect()


def get_sync_connection_url() -> str:
    """Get synchronous database connection URL"""
    db_config = get_db_config()
    return get_connection_url(db_config, is_async=False)


@contextmanager
def get_sync_session():
    """
    Synchronous context manager to get a database session
    
    Example usage:
    with get_sync_session() as session:
        result = session.execute(query)
        session.commit()
    """
    # Initialize database engine if not already initialized
    if _sync_engine is None or _sync_session_factory is None:
        init_sync_db_engine()
    
    # Create synchronous database session
    session = _sync_session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# =============================================================================
# CLEANUP FUNCTIONS (SHARED)
# =============================================================================

def clear_db_cache() -> None:
    """Clear database cache to force reconnection with new environment variables"""
    global _async_engine, _async_session_factory, _sync_engine, _sync_session_factory
    
    try:
        # Close and clear async engine
        if _async_engine is not None:
            try:
                _async_engine.sync_engine.dispose()
            except:
                pass
            _async_engine = None
        
        # Close and clear sync engine
        if _sync_engine is not None:
            _sync_engine.dispose()
            _sync_engine = None
        
        # Clear session factories
        _async_session_factory = None
        _sync_session_factory = None
        
        logger.info("Database cache cleared successfully")
    
    except Exception as e:
        logger.warning(f"Error while clearing database cache: {str(e)}")


async def dispose_engines() -> None:
    """Dispose database engines"""
    global _async_engine, _async_session_factory, _sync_engine, _sync_session_factory
    
    try:
        # Dispose asynchronous engine
        if _async_engine is not None:
            await _async_engine.dispose()
            _async_engine = None
        
        # Dispose synchronous engine
        if _sync_engine is not None:
            _sync_engine.dispose()
            _sync_engine = None
        
        # Reset session factories
        _async_session_factory = None
        _sync_session_factory = None
        
        logger.info("Database engines disposed successfully")
    
    except Exception as e:
        logger.error(f"Failed to dispose database engines: {str(e)}")