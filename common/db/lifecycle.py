# app/db/lifecycle.py
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from common.db.session import init_db_engine, dispose_engines, close_ssh_tunnel
from common.cache.redis_config import get_redis_client, close_redis_connection

# Set up logging
logger = logging.getLogger(__name__)

# Set max connections to test during startup
MAX_CONNECTIONS_TEST = 5  # Test with 5 connections at startup to verify pool

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for FastAPI database connections
    """
    # Startup: Initialize database connection
    try:
        logger.info("Initializing database connection")
        init_db_engine()
        
        # Test connection pool at startup to verify settings
        logger.info(f"Testing connection pool with {MAX_CONNECTIONS_TEST} concurrent connections")
        await _test_connection_pool(MAX_CONNECTIONS_TEST)
        
        logger.info("Database connection initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database connection: {str(e)}")
    
    # Startup: Initialize Redis connection
    try:
        logger.info("Initializing Redis connection")
        redis_client = await get_redis_client()
        await redis_client.ping()  # Simple test
        logger.info("Redis connection initialized successfully")
    except Exception as e:
        logger.warning(f"Redis initialization failed: {str(e)}. Some features may be degraded.")
        # Continue without Redis
    
    # Store startup time in application state
    app.state.startup_complete = True
    
    # Yield control to FastAPI
    yield
    
    # Shutdown: Clean up Redis resources
    try:
        logger.info("Cleaning up Redis resources")
        await close_redis_connection()
        logger.info("Redis resources cleaned up successfully")
    except Exception as e:
        logger.error(f"Error during Redis cleanup: {str(e)}")
    
    # Shutdown: Clean up database resources
    try:
        logger.info("Cleaning up database resources")
        await dispose_engines()
        close_ssh_tunnel()
        logger.info("Database resources cleaned up successfully")
    except Exception as e:
        logger.error(f"Error during database cleanup: {str(e)}")


async def _test_connection_pool(num_connections, max_retries=3):
    """
    Test the connection pool by creating multiple connections simultaneously
    With retry logic to handle temporary failures
    """
    from common.db.session import get_async_session, init_db_engine
    
    async def _test_single_connection(retry=0):
        try:
            async with get_async_session() as session:
                from sqlalchemy import text
                result = await session.execute(text("SELECT 1"))
                return True
        except Exception as e:
            if retry < max_retries:
                logger.warning(f"Connection test failed (attempt {retry+1}): {str(e)}")
                await asyncio.sleep(1)  # Wait before retry
                return await _test_single_connection(retry + 1)
            else:
                logger.error(f"Connection test failed after {max_retries} attempts: {str(e)}")
                return False
    
    # Try to reinitialize the engine once if it's the first attempt
    try:
        init_db_engine()
    except Exception as e:
        logger.warning(f"Engine initialization failed: {str(e)}")
    
    # Create multiple connection tasks
    tasks = [_test_single_connection() for _ in range(num_connections)]
    
    # Run all tasks concurrently
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Check results
    success_count = sum(1 for r in results if r is True)
    logger.info(f"Connection pool test: {success_count}/{num_connections} connections successful")
    
    if success_count < num_connections:
        logger.warning("Some connection tests failed - check RDS Proxy settings")
        
    # Return whether we had at least partial success
    return success_count > 0