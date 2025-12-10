"""
Rate limiting dependency for FastAPI routes.

This provides an alternative to middleware-based rate limiting that can
access the endpoint function directly.
"""

import logging
from fastapi import Request, HTTPException, status
from typing import Optional

logger = logging.getLogger(__name__)


async def check_rate_limit_dependency(request: Request):
    """
    Dependency that checks rate limits based on route decorator metadata.
    
    This should be added to routes that need rate limiting, or globally.
    """
    # This dependency will have access to the endpoint after routing
    # We can move the rate limit logic here
    pass


def get_endpoint_rate_limit(request: Request) -> Optional[dict]:
    """
    Get rate limit configuration from the endpoint's decorator.
    
    This works because it's called after FastAPI has resolved the endpoint.
    """
    try:
        endpoint = request.scope.get('endpoint')
        if endpoint and hasattr(endpoint, '__rate_limit__'):
            return endpoint.__rate_limit__
    except Exception as e:
        logger.debug(f"Error getting endpoint rate limit: {e}")
    
    return None
