# app/db/multi_db_lifecycle.py
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from common.db.multi_db_session import (
    init_multi_db_engine, 
    dispose_all_engines, 
    close_all_ssh_tunnels,
    DBType
)
from common.cache.redis_config import get_redis_client, close_redis_connection

# Set up logging
logger = logging.getLogger(__name__)

# Set max connections to test during startup
MAX_CONNECTIONS_TEST = 3  # Test with 3 connections per database at startup

@asynccontextmanager
async def multi_db_lifespan(app: FastAPI, db_types: list[DBType] = ["website", "portal"]):
    """
    Lifespan context manager for FastAPI with multiple database connections.
    
    Args:
        app: FastAPI application instance
        db_types: List of database types to initialize (default: ["website", "portal"])
    
    Example usage in main.py:
        from common.db.multi_db_lifecycle import multi_db_lifespan
        
        @asynccontextmanager
        async def lifespan(app: FastAPI):
            async with multi_db_lifespan(app):
                # Your other startup/shutdown logic here
                yield
        
        app = FastAPI(lifespan=lifespan)
    """
    # Startup: Initialize database connections for all types
    for db_type in db_types:
        try:
            logger.info(f"Initializing {db_type} database connection")
            init_multi_db_engine(db_type)
            
            # Test connection pool at startup
            logger.info(f"Testing {db_type} connection pool with {MAX_CONNECTIONS_TEST} concurrent connections")
            await _test_connection_pool(db_type, MAX_CONNECTIONS_TEST)
            
            logger.info(f"{db_type.capitalize()} database connection initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize {db_type} database connection: {str(e)}")
            # Continue with other databases even if one fails
    
    # Startup: Initialize Redis connection
    try:
        logger.info("Initializing Redis connection")
        redis_client = await get_redis_client()
        await redis_client.ping()
        logger.info("Redis connection initialized successfully")
    except Exception as e:
        logger.warning(f"Redis initialization failed: {str(e)}. Some features may be degraded.")
    
    # Store startup completion in application state
    app.state.startup_complete = True
    app.state.initialized_databases = db_types
    
    # Yield control to FastAPI
    yield
    
    # Shutdown: Clean up Redis resources
    try:
        logger.info("Cleaning up Redis resources")
        await close_redis_connection()
        logger.info("Redis resources cleaned up successfully")
    except Exception as e:
        logger.error(f"Error during Redis cleanup: {str(e)}")
    
    # Shutdown: Clean up all database resources
    try:
        logger.info("Cleaning up all database resources")
        await dispose_all_engines()
        close_all_ssh_tunnels()
        logger.info("All database resources cleaned up successfully")
    except Exception as e:
        logger.error(f"Error during database cleanup: {str(e)}")


async def _test_connection_pool(db_type: DBType, num_connections: int, max_retries: int = 3):
    """
    Test the connection pool for specific database type by creating multiple connections simultaneously.
    
    Args:
        db_type: Database type to test ("website" or "portal")
        num_connections: Number of concurrent connections to test
        max_retries: Maximum retry attempts per connection
    """
    from common.db.multi_db_session import get_multi_db_session, init_multi_db_engine
    
    async def _test_single_connection(retry: int = 0):
        try:
            async with get_multi_db_session(db_type) as session:
                from sqlalchemy import text
                result = await session.execute(text("SELECT 1"))
                return True
        except Exception as e:
            if retry < max_retries:
                logger.warning(f"{db_type} connection test failed (attempt {retry+1}): {str(e)}")
                await asyncio.sleep(1)
                return await _test_single_connection(retry + 1)
            else:
                logger.error(f"{db_type} connection test failed after {max_retries} attempts: {str(e)}")
                return False
    
    # Ensure engine is initialized
    try:
        init_multi_db_engine(db_type)
    except Exception as e:
        logger.warning(f"{db_type} engine initialization failed: {str(e)}")
    
    # Create multiple connection tasks
    tasks = [_test_single_connection() for _ in range(num_connections)]
    
    # Run all tasks concurrently
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Check results
    success_count = sum(1 for r in results if r is True)
    logger.info(f"{db_type.capitalize()} connection pool test: {success_count}/{num_connections} connections successful")
    
    if success_count < num_connections:
        logger.warning(f"Some {db_type} connection tests failed - check RDS Proxy settings")
    
    return success_count > 0
