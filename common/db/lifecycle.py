# app/db/lifecycle.py
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from common.db.session import init_db_engine, dispose_engines, close_ssh_tunnel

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
    
    # Store startup time in application state
    app.state.startup_complete = True
    
    # Yield control to FastAPI
    yield
    
    # Shutdown: Clean up database resources
    try:
        logger.info("Cleaning up database resources")
        await dispose_engines()
        close_ssh_tunnel()
        logger.info("Database resources cleaned up successfully")
    except Exception as e:
        logger.error(f"Error during database cleanup: {str(e)}")


async def _test_connection_pool(num_connections):
    """
    Test the connection pool by creating multiple connections simultaneously
    """
    from common.db.session import get_async_session
    
    async def _test_single_connection():
        try:
            async with get_async_session() as session:
                # Simple query to test connection - using the text() function to properly declare the SQL expression
                from sqlalchemy import text
                result = await session.execute(text("SELECT 1"))
                return True
        except Exception as e:
            logger.error(f"Connection test failed: {str(e)}")
            return False
    
    # Create multiple connection tasks
    tasks = [_test_single_connection() for _ in range(num_connections)]
    
    # Run all tasks concurrently
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Check results
    success_count = sum(1 for r in results if r is True)
    logger.info(f"Connection pool test: {success_count}/{num_connections} connections successful")
    
    if success_count < num_connections:
        logger.warning("Some connection tests failed - check RDS Proxy settings")