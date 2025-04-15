import os
import sys
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Any, Callable, Optional, Literal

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

async def run_handler_test(handler_func, request_obj):
    """Test a handler function with the given request object"""
    async with get_test_db() as session:
        return await handler_func(request_obj, session)

def test_handler(handler_func, request_obj, stage: str = 'dev', run_local: bool = True):

    setup_test_environment(stage, run_local=run_local)    
    return asyncio.run(run_handler_test(handler_func, request_obj))