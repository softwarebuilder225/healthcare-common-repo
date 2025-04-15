import asyncio
import os
import logging
from contextlib import asynccontextmanager

# Import your existing infrastructure
from common.db.session import get_async_db, init_db_engine

logger = logging.getLogger(__name__)

@asynccontextmanager
async def get_test_db():
    """
    Async context manager for getting a database session for testing
    
    Usage:
        async with get_test_db() as session:
            result = await your_handler(request, session)
    """
    # Force SSH tunnel usage for testing
    os.environ["USE_SSH_TUNNEL"] = "True"
    
    # Initialize DB engine with SSH tunnel
    init_db_engine()
    
    # Get session from your existing session factory
    db_gen = get_async_db()
    session = await anext(db_gen)
    
    try:
        yield session
    finally:
        # This is important: we need to properly "close" the generator
        # which will trigger the "finally" block in get_async_db()
        try:
            await db_gen.aclose()
        except Exception as e:
            logger.error(f"Error closing database session: {e}")