"""
Rate limiting decorators for FastAPI routes.

USAGE:
    @router.get("/endpoint")
    @with_rate_limit(requests=10, window=60)  # 10 requests per minute
    async def my_endpoint(db: DBSession):
        return {"data": "response"}
    
    OR use defaults from path pattern:
    
    @router.get("/site/detail/info")
    @with_rate_limit()  # Uses default limit for /site/detail path
    async def site_detail_info(db: DBSession, profile_id: str):
        return {"data": "response"}

Requirements:
- Decorator sets metadata that RateLimitMiddleware checks
- Explicit decorator limits override path-based defaults
- Authenticated users get multiplier (default 2x, configurable via RATE_LIMIT_AUTH_MULTIPLIER env var)
"""

import logging
from functools import wraps
from typing import Optional, Callable

logger = logging.getLogger(__name__)


def with_rate_limit(
    requests: Optional[int] = None,
    window: int = 60,
    authenticated_multiplier: Optional[float] = None,
    path: Optional[str] = None  # Path pattern to match against
):
    """
    Decorator to set rate limit for a specific route.
    
    Args:
        requests: Maximum number of requests allowed in the window.
                 If None, uses path-based default from RateLimitConfig.
        window: Time window in seconds (default: 60)
        authenticated_multiplier: Multiplier for authenticated users (default: uses global config)
        path: Optional path pattern to match (e.g., "/site/featured_sites"). 
              If not provided, decorator extracts it from the route definition.
    
    Example:
        @with_rate_limit(requests=20, window=60)
        @router.get("/api/data")
        async def get_data():
            return {"data": "value"}
        
        # Or specify path explicitly for complex matching:
        @with_rate_limit(requests=15, window=60, path="/site/featured_sites")
        @router.get("/featured_sites")
        async def featured():
            return {"data": "value"}
    """
    def decorator(func: Callable) -> Callable:
        # Store rate limit metadata on the function
        func.__rate_limit__ = {
            "requests": requests,
            "window": window,
            "authenticated_multiplier": authenticated_multiplier,
            "path": path,
            "func_name": func.__name__  # Store function name for debugging
        }
        
        # Don't wrap - just return the function with metadata attached
        # FastAPI needs to see the original function
        return func
    
    return decorator


def no_rate_limit():
    """
    Decorator to explicitly disable rate limiting for a route.
    
    Example:
        @router.get("/health")
        @no_rate_limit()
        async def health_check():
            return {"status": "ok"}
    """
    def decorator(func: Callable) -> Callable:
        # Mark function as exempt from rate limiting
        func.__rate_limit__ = {
            "requests": None,
            "window": None,
            "exempt": True
        }
        
        # Don't wrap - just return the function with metadata
        return func
    
    return decorator
