"""
Auto Token Refresh Middleware for FastAPI

This middleware automatically refreshes access tokens when they're close to expiring,
providing a seamless user experience without requiring explicit refresh calls.
"""

import logging
import time
from typing import Optional, Tuple
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
import jwt

from common.auth.jwt_utils import decode_token, refresh_access_token
from common.auth.dependencies import extract_token_from_request, create_device_fingerprint_from_request
from common.db.session import get_async_session

logger = logging.getLogger(__name__)

class AutoTokenRefreshMiddleware(BaseHTTPMiddleware):
    """
    Middleware that automatically refreshes access tokens when they're close to expiring.
    
    Features:
    - Checks token expiration on each request
    - Automatically refreshes tokens within the refresh window
    - Sets new tokens in response cookies
    - Handles both cookie and header-based authentication
    - Graceful fallback if refresh fails
    """
    
    def __init__(
        self, 
        app: ASGIApp, 
        refresh_window_seconds: int = 300,  # Refresh tokens expiring within 5 minutes
        excluded_paths: Optional[list] = None
    ):
        """
        Initialize the auto refresh middleware.
        
        Args:
            app: FastAPI application
            refresh_window_seconds: Time before expiration to trigger refresh (default: 5 minutes)
            excluded_paths: List of paths to exclude from auto-refresh (e.g., auth endpoints)
        """
        super().__init__(app)
        self.refresh_window_seconds = refresh_window_seconds
        self.excluded_paths = excluded_paths or [
            "/auth/",
            "/docs",
            "/redoc",
            "/openapi.json",
            "/health",
            "/"
        ]
    
    async def dispatch(self, request: Request, call_next):
        """
        Process the request and handle auto token refresh.
        """
        # Skip auto-refresh for excluded paths
        if self._is_excluded_path(request.url.path):
            return await call_next(request)
        
        # Skip non-authenticated requests (OPTIONS, public endpoints, etc.)
        if request.method == "OPTIONS":
            return await call_next(request)
        
        try:
            # Check if token needs refreshing
            refresh_result = await self._check_and_refresh_token(request)
            
            if refresh_result:
                new_token, refresh_token, expires_in = refresh_result
                
                # Continue with the original request
                response = await call_next(request)
                
                # Add new token to response cookies
                self._set_token_cookies(response, new_token, refresh_token, expires_in)
                
                # Add refresh headers for clients that prefer headers
                response.headers["X-Token-Refreshed"] = "true"
                response.headers["X-Token-Expires-In"] = str(expires_in)
                
                logger.info("Token automatically refreshed for user")
                return response
            else:
                # No refresh needed, continue normally
                return await call_next(request)
                
        except Exception as e:
            # If auto-refresh fails, continue with original request
            # The authentication will be handled by the endpoint dependencies
            logger.debug(f"Auto-refresh failed, continuing with original request: {str(e)}")
            return await call_next(request)
    
    def _is_excluded_path(self, path: str) -> bool:
        """Check if the path should be excluded from auto-refresh."""
        return any(excluded in path for excluded in self.excluded_paths)
    
    async def _check_and_refresh_token(self, request: Request) -> Optional[Tuple[str, str, int]]:
        """
        Check if token needs refreshing and perform refresh if necessary.
        
        Returns:
            Tuple of (new_access_token, refresh_token, expires_in) if refreshed, None otherwise
        """
        # Extract current access token
        access_token = extract_token_from_request(request)
        if not access_token:
            return None
        
        try:
            # Decode token to check expiration
            payload = decode_token(access_token, expected_type="access")
            exp_timestamp = payload.get("exp")
            
            if not exp_timestamp:
                return None
            
            # Calculate time until expiration
            current_time = time.time()
            time_until_expiry = exp_timestamp - current_time
            
            # Check if token needs refreshing (within refresh window)
            if time_until_expiry > self.refresh_window_seconds:
                return None  # Token is still valid for a while
            
            if time_until_expiry <= 0:
                return None  # Token already expired, let endpoint handle it
            
            logger.info(f"Token expires in {time_until_expiry:.1f} seconds, triggering auto-refresh")
            
            # Get refresh token from cookies
            refresh_token = request.cookies.get("kitsa_refresh_token")
            if not refresh_token:
                logger.debug("No refresh token available for auto-refresh")
                return None
            
            # Create device fingerprint for refresh
            device_fingerprint = create_device_fingerprint_from_request(request)
            
            # Perform token refresh using database session
            async with get_async_session() as db:
                refresh_result = await refresh_access_token(
                    db=db,
                    refresh_token=refresh_token,
                    device_fingerprint=device_fingerprint
                )
                
                if refresh_result:
                    new_access_token, same_refresh_token, access_expires, _ = refresh_result
                    from datetime import datetime, timezone
                    expires_in = max(0, int((access_expires - datetime.now(timezone.utc)).total_seconds()))
                    return new_access_token, same_refresh_token, expires_in
                else:
                    logger.debug("Token refresh failed during auto-refresh")
                    return None
                    
        except jwt.ExpiredSignatureError:
            # Access token already expired, let endpoint handle it
            return None
        except jwt.InvalidTokenError:
            # Invalid token, let endpoint handle it
            return None
        except Exception as e:
            logger.warning(f"Unexpected error during token refresh check: {str(e)}")
            return None
    
    def _set_token_cookies(self, response: Response, access_token: str, refresh_token: str, expires_in: int):
        """
        Set authentication cookies in the response.
        
        Args:
            response: FastAPI response object
            access_token: New access token
            refresh_token: Refresh token (unchanged)
            expires_in: Access token expiration time in seconds
        """
        try:
            # Set access token cookie
            response.set_cookie(
                key="kitsa_access_token",
                value=access_token,
                max_age=expires_in,
                httponly=True,
                secure=True,  # HTTPS only
                samesite="strict",
                path="/"
            )
            
            # Keep the existing refresh token cookie (no need to refresh it)
            # The refresh token cookie should already be set with longer expiration
            
            logger.debug("Token cookies updated in response")
            
        except Exception as e:
            logger.error(f"Failed to set token cookies: {str(e)}")


class TokenRefreshConfig:
    """Configuration class for token refresh middleware."""
    
    # Default refresh window (5 minutes before expiration)
    DEFAULT_REFRESH_WINDOW = 300
    
    # Paths that should never trigger auto-refresh
    DEFAULT_EXCLUDED_PATHS = [
        "/auth/login",
        "/auth/register", 
        "/auth/refresh",
        "/auth/logout",
        "/auth/oauth",
        "/docs",
        "/redoc", 
        "/openapi.json",
        "/health",
        "/",
        "/favicon.ico"
    ]
    
    @classmethod
    def create_middleware(
        cls, 
        app: ASGIApp,
        refresh_window_seconds: int = None,
        excluded_paths: list = None
    ) -> AutoTokenRefreshMiddleware:
        """
        Create configured auto refresh middleware.
        
        Args:
            app: FastAPI application
            refresh_window_seconds: Custom refresh window (default: 5 minutes)
            excluded_paths: Custom excluded paths (default: auth endpoints)
        
        Returns:
            Configured middleware instance
        """
        return AutoTokenRefreshMiddleware(
            app=app,
            refresh_window_seconds=refresh_window_seconds or cls.DEFAULT_REFRESH_WINDOW,
            excluded_paths=excluded_paths or cls.DEFAULT_EXCLUDED_PATHS
        )


# Utility functions for manual token refresh handling

async def check_token_expiry(request: Request) -> Optional[dict]:
    """
    Check if the current request's token is close to expiring.
    
    Args:
        request: FastAPI request object
    
    Returns:
        Dict with expiry info or None if no token/not expiring soon
    """
    access_token = extract_token_from_request(request)
    if not access_token:
        return None
    
    try:
        payload = decode_token(access_token, expected_type="access")
        exp_timestamp = payload.get("exp")
        
        if not exp_timestamp:
            return None
        
        current_time = time.time()
        time_until_expiry = exp_timestamp - current_time
        
        return {
            "expires_at": exp_timestamp,
            "time_until_expiry": time_until_expiry,
            "needs_refresh": time_until_expiry <= TokenRefreshConfig.DEFAULT_REFRESH_WINDOW,
            "is_expired": time_until_expiry <= 0
        }
        
    except Exception:
        return None


def get_token_refresh_headers(expires_in: int) -> dict:
    """
    Get headers to include in responses when tokens are refreshed.
    
    Args:
        expires_in: Token expiration time in seconds
    
    Returns:
        Dict of headers to add to response
    """
    return {
        "X-Token-Refreshed": "true",
        "X-Token-Expires-In": str(expires_in),
        "X-Token-Type": "Bearer"
    }