import os
import sys
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Any, Callable, Optional, Literal

from common.db.direct_async_db_connect import get_db_session
from common.cache.redis_session import get_redis_session

logger = logging.getLogger(__name__)


def setup_test_environment(stage: str = 'dev', run_local: bool = True):
    
    # Validate stage
    if stage not in ("dev", "stg", "prd"):
        logger.warning(f"Invalid stage: {stage}. Using 'dev' instead.")
        return
    
    # Set environment variables
    os.environ["STAGE"] = stage
    os.environ["RUN_LOCAL"] = "true" if run_local else "false"
    
    if run_local:
        os.environ["USE_SSH_TUNNEL"] = "True"
    
    try:
        # Remove cached modules that might have used old settings
        for module_name in list(sys.modules.keys()):
            if module_name.startswith('common.') and not module_name.endswith('utils_test'):
                del sys.modules[module_name]

        # Clear settings cache
        from common.utils.config_settings import clear_settings_cache
        clear_settings_cache()
        
        # Verify settings are correct
        from common.utils.config_settings import get_settings
        settings = get_settings()
        
        logger.info(f"TEST SETTINGS: STAGE={settings.STAGE}, RUN_LOCAL={settings.RUN_LOCAL}")
        logger.info(f"FRONTEND_URL={settings.FRONTEND_URL}, USE_SSH_TUNNEL={settings.USE_SSH_TUNNEL}")
        
            
    except Exception as e:
        logger.exception(f"Failed in setup_test_environment: {e}")


@asynccontextmanager
async def get_test_db():
    """
    Get a database session for testing.
    Reuses existing connection pool and SSH tunnel.
    """
    # Force re-initialization of database with test settings
    from common.db.session import init_db_engine, get_async_db
    
    # Make sure engine is initialized with our test settings
    init_db_engine()
    
    # Use the existing get_async_db function which should handle session creation
    db_gen = get_async_db()
    
    try:
        # Get the session from the generator
        session = await db_gen.__anext__()
        
        try:
            yield session
            # For tests, always rollback to keep the database clean
            await session.rollback()
        finally:
            # Close the session by exhausting the generator
            try:
                await db_gen.__anext__()
            except StopAsyncIteration:
                pass
            
    except Exception as e:
        logger.error(f"Error in get_test_db: {str(e)}")
        raise

async def run_handler_test(handler_func: Callable, request_obj: Any) -> Any:
    """
    Run a handler function with request object and database session
    Now with Redis support
    """
    try:
        # Get database session
        async with get_db_session() as db_session:
            # Try to get Redis session, with fallback for handlers that need it
            try:
                async with get_redis_session() as redis_session:
                    # Check the handler's signature to see if it needs Redis
                    import inspect
                    sig = inspect.signature(handler_func)
                    
                    # If handler expects Redis parameter, provide it
                    if 'redis' in sig.parameters:
                        return await handler_func(request_obj, db_session, redis_session)
                    else:
                        return await handler_func(request_obj, db_session)
            except ImportError:
                # Redis might not be available in the test environment
                logger.warning("Redis session not available for testing")
                return await handler_func(request_obj, db_session)
            except Exception as e:
                # Fallback to just DB session if Redis fails
                logger.warning(f"Redis error in test handler: {e}. Trying without Redis.")
                
                # Create a simple mock Redis for testing
                class MockRedis:
                    async def get(self, key):
                        return None
                    async def setex(self, key, ttl, value):
                        return True
                    async def ping(self):
                        return True
                
                # If handler expects Redis, provide mock
                if 'redis' in inspect.signature(handler_func).parameters:
                    return await handler_func(request_obj, db_session, MockRedis())
                else:
                    return await handler_func(request_obj, db_session)
    except Exception as e:
        logger.error(f"Error in get_test_db: {e}", exc_info=True)
        raise

def test_handler(handler_func: Callable, request_obj: Any, stage: Optional[str] = None) -> Any:
    """
    Test utility for handler functions
    If stage is provided, it will be used to determine the database connection
    """
    if stage:
        # Set environment variable for stage
        os.environ["STAGE"] = stage
    
    return asyncio.run(run_handler_test(handler_func, request_obj))