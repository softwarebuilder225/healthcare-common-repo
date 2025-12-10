"""
Authentication Context Middleware for FastAPI

This middleware extracts JWT authentication early in the request lifecycle
and sets request.state.user_context so that downstream middleware (like rate limiting)
can access user information before route handlers execute.

CRITICAL: This middleware must be added BEFORE RateLimitMiddleware and other
security middleware that need to differentiate authenticated vs unauthenticated users.
"""

import logging
from typing import Optional
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class AuthContextMiddleware(BaseHTTPMiddleware):
    """
    Middleware to extract authentication context early in request lifecycle.
    
    This allows other middleware (rate limiting, bot detection) to identify
    authenticated users before route handlers execute.
    """
    
    def __init__(self, app):
        super().__init__(app)
        self.logger = logging.getLogger(__name__)
    
    async def dispatch(self, request: Request, call_next):
        """Extract JWT and set user context on request.state"""
        
        # Initialize user_context to None
        request.state.user_context = None
        
        try:
            # Import here to avoid circular dependencies
            from common.auth.jwt_utils import decode_token
            
            # Try to get token from cookie first (primary method)
            token = request.cookies.get("kitsa_access_token")
            
            # Fallback to Authorization header
            if not token:
                auth_header = request.headers.get("Authorization")
                if auth_header and auth_header.startswith("Bearer "):
                    token = auth_header.replace("Bearer ", "")
            
            # If we have a token, try to decode it
            if token:
                try:
                    # Decode token without signature verification for performance
                    # Full verification will happen in route dependencies if needed
                    payload = decode_token(token, expected_type="access", verify_signature=False)
                    
                    # Extract user context from JWT payload
                    request.state.user_context = {
                        "user_id": int(payload.get("sub")),
                        "active_org_id": payload.get("active_org_id"),
                        "role": payload.get("role"),
                        "org_type": payload.get("org_type"),
                        "jti": payload.get("jti"),
                    }
                    
                    self.logger.debug(f"Authenticated user {request.state.user_context['user_id']} for {request.url.path}")
                    
                except Exception as e:
                    # Token invalid or expired - this is normal, just means unauthenticated
                    self.logger.debug(f"Could not decode JWT: {e}")
                    request.state.user_context = None
        
        except Exception as e:
            # If JWT handler import fails or other unexpected error, log and continue
            self.logger.error(f"Error in AuthContextMiddleware: {e}", exc_info=True)
            request.state.user_context = None
        
        # Continue processing request
        response = await call_next(request)
        return response
