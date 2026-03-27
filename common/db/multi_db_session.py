# common/db/multi_db_session.py
import logging
from typing import Optional, Dict, Any, Literal
from contextlib import asynccontextmanager

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from common.db.config import get_parameter_value, get_secret_value, GlobalCache
from common.utils.config_settings import get_settings

# Set up logging
logger = logging.getLogger(__name__)

# Database type literal for type safety
DBType = Literal["website", "portal"]

# Global variables for multi-database support
_engines: Dict[str, Any] = {}  # Stores engines by db_type
_session_factories: Dict[str, Any] = {}  # Stores session factories by db_type


def get_multi_db_connection_url(
    db_type: DBType,
    is_async: bool = True,
) -> str:
    """Generate database connection URL for specific database type.

    Local (RUN_LOCAL=True): connects to the localhost port opened by connect.sh.
    Production/staging: direct RDS Proxy endpoint with SSL/TLS.
    """
    settings = get_settings()

    secret_arn = get_parameter_value(
        f'/{settings.PROJECT_NAME}/{settings.STAGE}/{db_type}/cdk/rds_pgdb/secret_arn'
    )
    secret = get_secret_value(secret_arn)
    proxy_endpoint = get_parameter_value(
        f'/{settings.PROJECT_NAME}/{settings.STAGE}/{db_type}/cdk/rds_pgdb/proxy_endpoint'
    )

    dialect = "postgresql+asyncpg" if is_async else "postgresql"

    if settings.RUN_LOCAL:
        host = "127.0.0.1"
        port = str(settings.get_local_db_port(db_type))
        logger.info(f"Using local SSM tunnel for {db_type} on {host}:{port}")
        return f"{dialect}://{secret['username']}:{secret['password']}@{host}:{port}/{secret['dbname']}"

    # Production/staging: direct RDS Proxy with mandatory TLS
    ssl_param = "ssl=require" if is_async else "sslmode=require"
    logger.debug(f"Using direct RDS Proxy connection for {db_type} with SSL/TLS")
    return f"{dialect}://{secret['username']}:{secret['password']}@{proxy_endpoint}:5432/{secret['dbname']}?{ssl_param}"


def init_multi_db_engine(db_type: DBType) -> None:
    """Initialize database engine for specific database type"""
    global _engines, _session_factories
    
    # Check if already initialized
    engine_key = f"{db_type}_async"
    if engine_key in _engines and engine_key in _session_factories:
        return
    
    try:
        # Create asynchronous engine
        async_url = get_multi_db_connection_url(db_type, is_async=True)
        engine = create_async_engine(
            async_url,
            **GlobalCache.DB_POOL_CONFIG,
            echo=False
        )
        
        # Create session factory
        session_factory = sessionmaker(
            class_=AsyncSession,
            autocommit=False,
            autoflush=False,
            bind=engine,
            expire_on_commit=False
        )
        
        _engines[engine_key] = engine
        _session_factories[engine_key] = session_factory
        
        logger.info(f"Database engine for {db_type} initialized successfully")
    
    except Exception as e:
        logger.error(f"Failed to initialize {db_type} database engine: {str(e)}")
        raise


async def get_multi_db(db_type: DBType) -> AsyncSession:
    """
    Get asynchronous database session for specific database type.
    Use this for FastAPI dependency injection.
    
    Example:
        from fastapi import Depends
        from common.db.multi_db_session import get_multi_db, DBType
        
        async def get_website_db():
            async for session in get_multi_db("website"):
                yield session
        
        @app.get("/users")
        async def get_users(db: AsyncSession = Depends(get_website_db)):
            ...
    """
    # Initialize engine if not already initialized
    engine_key = f"{db_type}_async"
    if engine_key not in _engines or engine_key not in _session_factories:
        init_multi_db_engine(db_type)
    
    # Create database session
    db = _session_factories[engine_key]()
    try:
        yield db
        if db.in_transaction():
            await db.commit()
    except Exception:
        if db.in_transaction():
            await db.rollback()
        raise
    finally:
        await db.close()


@asynccontextmanager
async def get_multi_db_session(db_type: DBType):
    """
    Async context manager to get a database session for specific database type.
    
    Example usage:
        from common.db.multi_db_session import get_multi_db_session
        
        async with get_multi_db_session("website") as session:
            result = await session.execute(query)
            await session.commit()
    """
    # Initialize engine if not already initialized
    engine_key = f"{db_type}_async"
    if engine_key not in _engines or engine_key not in _session_factories:
        init_multi_db_engine(db_type)
    
    # Create database session
    session = _session_factories[engine_key]()
    try:
        yield session
        await session.commit()
    except Exception:
        await session.rollback()
        raise
    finally:
        await session.close()


async def dispose_all_engines() -> None:
    """Dispose all database engines"""
    global _engines, _session_factories
    
    try:
        for engine_key, engine in _engines.items():
            await engine.dispose()
            logger.info(f"Engine {engine_key} disposed successfully")
        
        _engines.clear()
        _session_factories.clear()
        
        logger.info("All database engines disposed successfully")
    
    except Exception as e:
        logger.error(f"Failed to dispose database engines: {str(e)}")
