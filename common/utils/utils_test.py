import os
import sys
import asyncio
import logging
from io import BytesIO
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Any, Callable, Optional, Literal

from common.db.direct_async_db_connect import get_db_session
from common.cache.redis_session import get_redis_session
from common.utils.utils_logging import setup_logging, logger


def MockUploadFile(filename: str = "test.jpg", size: tuple = (100, 100), color: str = 'red'):
    """
    Create a mock UploadFile for testing file uploads.
    Creates a test image programmatically for upload testing.
    Returns an actual FastAPI UploadFile instance for proper Pydantic validation.
    
    Example:
        mock_photo = MockUploadFile("test-logo.jpg", size=(200, 200), color='blue')
        request = SomeRequest(photo=mock_photo)
    """
    from fastapi import UploadFile as FastAPIUploadFile
    from PIL import Image
    
    # Create a valid test image programmatically
    test_image = Image.new('RGB', size, color=color)
    
    # Save to BytesIO as JPEG
    image_buffer = BytesIO()
    test_image.save(image_buffer, format='JPEG', quality=90)
    
    # Reset buffer position for reading
    image_buffer.seek(0)
    
    # Return actual FastAPI UploadFile instance
    return FastAPIUploadFile(
        file=image_buffer,
        filename=filename,
        headers={"content-type": "image/jpeg"}
    )


def setup_test_environment(
    stage: str = 'dev', 
    run_local: bool = True,
    enable_logging: bool = True,
    log_level: Optional[str] = None
):
    """
    Set up test environment with proper configuration and logging.
    
    Args:
        stage: Stage to test against (dev/stg/prd)
        run_local: Whether running locally (enables SSH tunnel, DEBUG logging)
        enable_logging: Whether to set up centralized logging (default: True)
        log_level: Optional log level override (DEBUG, INFO, WARNING, ERROR)
    
    Example:
        # In your test file's __main__ block:
        if __name__ == "__main__":
            setup_test_environment(stage='dev')  # Automatically enables logging
            
            # Run your tests...
            result = test_handler(handler_send_message, request, stage='dev')
    """
    
    # Validate stage
    if stage not in ("dev", "stg", "prd"):
        logger.warning(f"Invalid stage: {stage}. Using 'dev' instead.")
        return
    
    # Set environment variables
    os.environ["STAGE"] = stage
    os.environ["RUN_LOCAL"] = "true" if run_local else "false"
    
    if run_local:
        os.environ["USE_SSH_TUNNEL"] = "True"
    
    # Initialize logging FIRST (before other imports that might use logger)
    if enable_logging:
        setup_logging(log_level=log_level)
        logger.info("🧪 Test environment initialized with centralized logging")
    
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

async def run_handler_test(handler_func: Callable, request_obj: Any, dual_db: bool = False) -> Any:
    """
    Run a handler function with request object and database session.
    If dual_db=True, opens both portal (db_t) and website (db_m) sessions
    and calls handler(request, db_t, db_m).
    """
    import inspect
    from common.db.multi_db_session import get_multi_db_session

    if dual_db:
        async with get_multi_db_session("portal") as db_t:
            async with get_multi_db_session("website") as db_m:
                return await handler_func(request_obj, db_t, db_m)

    try:
        # Get database session
        async with get_db_session() as db_session:
            # Try to get Redis session, with fallback for handlers that need it
            try:
                async with get_redis_session() as redis_session:
                    # Check the handler's signature to see if it needs Redis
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

def test_handler(
    handler_func: Callable, 
    request_obj: Any, 
    stage: Optional[str] = None,
    db: Optional[Literal['m', 't', 'mt']] = None,
    enable_logging: bool = True,
    log_level: Optional[str] = None
) -> Any:
    """
    Test utility for handler functions with automatic logging setup.
    
    Args:
        handler_func: The handler function to test
        request_obj: The request object to pass to the handler
        stage: Optional stage (dev/stg/prd) for database connection
        db: Database selector:
              'm'  - website DB only: handler(request, db_m)
              't'  - portal DB only:  handler(request, db_t)
              'mt' - both DBs:        handler(request, db_t, db_m)
        enable_logging: Whether to set up centralized logging (default: True)
        log_level: Optional log level override (DEBUG, INFO, WARNING, ERROR)
    
    Example:
        # Basic usage - uses main/website DB
        result = test_handler(handler_send_message, request, stage='dev')
        
        # Use trials/portal database
        result = test_handler(handler_my_trials, request, stage='dev', db='t')
        
        # Use both databases (portal as db_t, website as db_m)
        result = test_handler(handler_ctgov_add, request, stage='dev', db='mt')
    """
    if stage:
        # Set environment variable for stage
        os.environ["STAGE"] = stage
    
    # Set database type based on db parameter
    if db:
        if db == 't':
            os.environ['TYPE'] = 'portal'
        elif db == 'm':
            os.environ['TYPE'] = 'website'
        elif db == 'mt':
            pass  # Both sessions opened directly via get_multi_db_session in run_handler_test
        else:
            logger.warning(f"Invalid db parameter: {db}. Use 'm', 't', or 'mt'")
    
    # Clear both settings and database caches to pick up new TYPE
    try:
        from common.utils.config_settings import clear_settings_cache
        clear_settings_cache()
    except (ImportError, AttributeError):
        pass
    
    try:
        from common.db.session import clear_db_cache
        clear_db_cache()
    except (ImportError, AttributeError):
        pass
    
    # Set RUN_LOCAL to enable DEBUG logging by default in tests
    if enable_logging and 'RUN_LOCAL' not in os.environ:
        os.environ['RUN_LOCAL'] = 'true'
    
    # Initialize centralized logging if requested
    if enable_logging:
        setup_logging(log_level=log_level)
        db_info = f" [DB: {'portal' if db == 't' else 'website' if db == 'm' else 'portal+website' if db == 'mt' else 'default'}]" if db else ""
        logger.info(f"🧪 Running test: {handler_func.__name__}{db_info}")
    
    return asyncio.run(run_handler_test(handler_func, request_obj, dual_db=(db == 'mt')))