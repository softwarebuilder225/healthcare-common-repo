import logging
import asyncio
from contextlib import asynccontextmanager
from typing import Callable, Any, TypeVar, Coroutine
from functools import wraps

from common.db.session import init_db_engine, dispose_engines, close_ssh_tunnel, get_async_session

# Set up logging
logger = logging.getLogger(__name__)

@asynccontextmanager
async def get_db_session(force_renew: bool = False):
    """
    Get an async session - wrapper around session.get_async_session
    This is the main function that handlers should import and use.
    
    Example usage:
    async with get_db_session() as session:
        # Use session for database operations
        result = await session.execute(query)
    """
    async with get_async_session(force_renew=force_renew) as session:
        yield session


# Type variable for function return
T = TypeVar('T')

def direct_async_db_connect(func: Callable[..., Coroutine[Any, Any, T]]) -> Callable[..., Coroutine[Any, Any, T]]:
    """
    Decorator for async functions that need database access
    
    Example usage:
    @direct_async_db_connect
    async def process_data():
        # Your database operations here
        return await your_db_query()
    """
    @wraps(func)
    async def wrapper(*args, **kwargs):
        # Initialize connection
        init_db_engine()
        
        try:
            # Call the wrapped function
            return await func(*args, **kwargs)
        finally:
            # Properly await the cleanup
            await dispose_engines()
            close_ssh_tunnel()
    
    return wrapper