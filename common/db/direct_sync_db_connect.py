import logging
from contextlib import contextmanager
from typing import Callable, Any, TypeVar
from functools import wraps

from common.db.session import (
    init_sync_db_engine, 
    dispose_sync_engines, 
    close_ssh_tunnel, 
    get_sync_session,
    get_sync_connection_url
)

# Set up logging
logger = logging.getLogger(__name__)

@contextmanager
def get_db_session():
    """
    Get a sync session - wrapper around session.get_sync_session
    This is the main function that handlers should import and use.
    
    Example usage:
    with get_db_session() as session:
        # Use session for database operations
        result = session.execute(query)
    """
    with get_sync_session() as session:
        yield session


# Type variable for function return
T = TypeVar('T')

def direct_sync_db_connect(func: Callable[..., T]) -> Callable[..., T]:
    """
    Decorator for synchronous functions that need database access
    
    Example usage:
    @direct_sync_db_connect
    def process_data():
        # Your database operations here
        return your_db_query()
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Initialize connection
        init_sync_db_engine()
        
        try:
            # Call the wrapped function
            return func(*args, **kwargs)
        finally:
            # Clean up resources
            dispose_sync_engines()
            close_ssh_tunnel()
    
    return wrapper