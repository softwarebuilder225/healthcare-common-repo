"""
Rate Limiting Middleware for FastAPI

Provides Redis-based rate limiting with configurable limits per route pattern.
Supports both IP-based and user-based rate limiting.
"""

import logging
import time
import asyncio
import uuid
from typing import Optional, Dict, Callable, Tuple
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response, JSONResponse

logger = logging.getLogger(__name__)


class RateLimitConfig:
    """Configuration for rate limiting rules"""
    import os
    
    # Default rate limits (when no explicit decorator is present)
    # Both authenticated and unauthenticated get same base limit
    # Unauthenticated: tracked per device fingerprint (SHA256 of user_agent + protocol)
    # Authenticated: tracked per user_id
    # Real scraping protection comes from pagination limits (4-5 pages for unauth)
    DEFAULT_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_DEFAULT_PER_MIN", "120"))  # 120/min
    DEFAULT_LIMIT_PER_HOUR = int(os.getenv("RATE_LIMIT_DEFAULT_PER_HOUR", "500"))  # 500/hour
    
    # Default rate limit for routes without explicit @with_rate_limit() decorator
    # This is applied after the authenticated/unauthenticated distinction
    DEFAULT_LIMIT = (60, 60)  # 60 requests per minute (fallback)
    
    # Daily caps per account (applies only to authenticated users)
    # Free tier: 1000 requests per day
    # Prevents authenticated scrapers from harvesting data
    DAILY_CAP_FREE_TIER = 1000
    DAILY_CAP_PAID_TIER = 100000  # For future paid tiers
    DAILY_CAP_ENTERPRISE = None  # None = unlimited
    
    # Control whether to include rate limit headers in responses
    # Set to False to improve CloudFront caching and reduce overhead
    # Clients will only see 429 errors when limits are exceeded
    INCLUDE_RATE_LIMIT_HEADERS = os.getenv("RATE_LIMIT_INCLUDE_HEADERS", "false").lower() == "true"


class RateLimiter:
    """Redis-based rate limiter using sliding window algorithm"""
    
    def __init__(self, redis_client):
        self.redis = redis_client
        self.logger = logging.getLogger(__name__)
    
    async def check_daily_cap(
        self,
        user_id: str,
        daily_cap: int
    ) -> Tuple[bool, Dict]:
        """
        Check if user has exceeded their daily request cap
        
        Args:
            user_id: User identifier
            daily_cap: Maximum requests per day
            
        Returns:
            (is_limited, info_dict) with daily cap information
        """
        if daily_cap is None:
            # No cap for this tier (enterprise)
            return False, {"daily_remaining": -1, "daily_total": -1}
        
        try:
            current_time = time.time()
            import datetime
            today = datetime.datetime.utcnow().strftime("%Y-%m-%d")
            
            # Redis key for daily counter
            key = f"daily_cap:{user_id}:{today}"
            
            # Increment counter
            count = await self.redis.incr(key)
            
            # Set expiry for 48 hours (cleanup)
            if count == 1:
                await self.redis.expire(key, 48 * 60 * 60)
            
            # Check if cap exceeded
            if count > daily_cap:
                return True, {
                    "daily_remaining": 0,
                    "daily_total": daily_cap,
                    "daily_reset": int(current_time + (24 * 60 * 60))  # Next day
                }
            
            return False, {
                "daily_remaining": daily_cap - count,
                "daily_total": daily_cap
            }
            
        except Exception as e:
            self.logger.error(f"Daily cap check error for {user_id}: {e}")
            # Fail open
            return False, {"daily_remaining": daily_cap, "daily_total": daily_cap}
    
    async def is_rate_limited(
        self, 
        identifier: str, 
        max_requests: int, 
        window_seconds: int,
        endpoint_path: str = None
    ) -> Tuple[bool, Dict]:
        """
        Check if identifier has exceeded rate limit using sliding window
        
        Args:
            identifier: Unique identifier (IP, user_id, etc.)
            max_requests: Maximum requests allowed in window
            window_seconds: Time window in seconds
            endpoint_path: Optional endpoint path for per-endpoint rate limiting
            
        Returns:
            (is_limited, info_dict) where info_dict contains:
                - remaining: requests remaining
                - reset: timestamp when limit resets
                - total: total limit
        """
        try:
            current_time = time.time()
            window_start = current_time - window_seconds
            
            # Redis key for this identifier - include endpoint path for per-endpoint limits
            if endpoint_path:
                key = f"rate_limit:{identifier}:{endpoint_path}"
            else:
                key = f"rate_limit:{identifier}"
            
            # Use Redis sorted set for sliding window
            # Remove old entries outside the window
            await self.redis.zremrangebyscore(key, 0, window_start)
            
            # Count requests in current window
            request_count = await self.redis.zcard(key)
            
            # Check if limit exceeded
            if request_count >= max_requests:
                # Get the oldest request timestamp to calculate reset time
                oldest_requests = await self.redis.zrange(key, 0, 0, withscores=True)
                if oldest_requests:
                    oldest_timestamp = oldest_requests[0][1]
                    reset_time = oldest_timestamp + window_seconds
                else:
                    reset_time = current_time + window_seconds
                
                return True, {
                    "remaining": 0,
                    "reset": int(reset_time),
                    "total": max_requests,
                    "retry_after": int(reset_time - current_time)
                }
            
            # Add current request to the sorted set with UUID to prevent collisions
            # Use UUID as part of member name to handle concurrent requests at same timestamp
            member_name = f"{current_time}:{uuid.uuid4()}"
            await self.redis.zadd(key, {member_name: current_time})
            
            # Set expiry on the key (cleanup)
            await self.redis.expire(key, window_seconds + 60)
            
            # Calculate remaining requests
            remaining = max_requests - request_count - 1
            reset_time = current_time + window_seconds
            
            return False, {
                "remaining": remaining,
                "reset": int(reset_time),
                "total": max_requests,
                "retry_after": 0
            }
            
        except Exception as e:
            self.logger.error(f"Rate limiter error for {identifier}: {e}")
            # Fail open - don't block requests if Redis is down
            return False, {
                "remaining": max_requests,
                "reset": int(time.time() + window_seconds),
                "total": max_requests,
                "retry_after": 0
            }


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware to apply rate limiting to requests"""
    
    # Class variable to store FastAPI app reference (set before adding middleware)
    _fastapi_app_instance = None
    
    @classmethod
    def set_app(cls, app):
        """Set the FastAPI app instance for route registry building"""
        cls._fastapi_app_instance = app
    
    def __init__(self, app, redis_available_checker: Callable = None):
        super().__init__(app)
        self.redis_available_checker = redis_available_checker
        self.logger = logging.getLogger(__name__)
        self.rate_limiter = None
        self._rate_limit_registry = {}  # path -> rate_limit_config mapping
        self._registry_built = False
        self._registry_lock = asyncio.Lock()  # Prevent race conditions during registry build
        
        # Don't build registry here - routes haven't been registered yet!
        # Will build on first request
    
    def _build_rate_limit_registry(self):
        """Build a registry of paths to rate limit configs from route decorators"""
        if self._registry_built:
            return
        
        try:
            # Use the class-level FastAPI app instance
            if not RateLimitMiddleware._fastapi_app_instance:
                self.logger.error("FastAPI app instance not set! Call RateLimitMiddleware.set_app() before adding middleware")
                return
            
            # Check if routes are registered yet - they're added after middleware in main.py
            if not hasattr(RateLimitMiddleware._fastapi_app_instance, 'routes') or len(RateLimitMiddleware._fastapi_app_instance.routes) == 0:
                self.logger.warning("No routes found yet - will retry on next request")
                return
            
            for route in RateLimitMiddleware._fastapi_app_instance.routes:
                if hasattr(route, 'endpoint') and hasattr(route, 'path'):
                    endpoint = route.endpoint
                    if hasattr(endpoint, '__rate_limit__'):
                        rate_limit = endpoint.__rate_limit__
                        # route.path includes the full path with prefix
                        # e.g., /site/featured_sites not just /featured_sites
                        route_path = route.path
                        self._rate_limit_registry[route_path] = rate_limit
                        self.logger.info(f"Registered rate limit for {route_path}: requests={rate_limit.get('requests')}, window={rate_limit.get('window')}")
            
            self._registry_built = True
            self.logger.info(f"Built rate limit registry with {len(self._rate_limit_registry)} routes")
        except Exception as e:
            self.logger.error(f"Error building rate limit registry: {e}", exc_info=True)
    
    async def _get_rate_limiter(self):
        """Lazy load rate limiter when Redis is available"""
        if self.rate_limiter is None and self.redis_available_checker:
            try:
                from common.cache.redis_config import get_redis_client
                redis_client = await get_redis_client()
                self.rate_limiter = RateLimiter(redis_client)
            except Exception as e:
                self.logger.warning(f"Could not initialize rate limiter: {e}")
        return self.rate_limiter
    
    def _get_client_identifier(self, request: Request) -> str:
        """
        Get unique identifier for the client
        Prioritizes: user_id > API key > device fingerprint (user agent hash)
        
        ANTI-SCRAPING STRATEGY:
        - Unauthenticated (fingerprint): Lenient rate limits + pagination restricted to 4-5 pages
        - Authenticated (user_id): Strict rate limits + full pagination access
        This allows genuine new users to explore while preventing scraping
        
        Device fingerprint is SHA256(user_agent + protocol) - each device gets its own rate limit.
        This prevents shared IP problems (offices, universities) while still preventing abuse.
        """
        # Check if user is authenticated (from your auth system)
        try:
            if hasattr(request.state, 'user_context') and request.state.user_context:
                user_id = request.state.user_context.get('user_id')
                if user_id:
                    return f"user:{user_id}"
        except Exception:
            # If user context is not accessible, fall through to fingerprint
            pass
        
        # Check for API key (if you implement it)
        api_key = request.headers.get("X-API-Key")
        if api_key:
            return f"api_key:{api_key}"
        
        # For unauthenticated users: Use device fingerprint (user agent hash)
        # This is consistent with existing auth system and prevents shared IP issues
        try:
            from common.auth.dependencies import create_device_fingerprint_from_request
            fingerprint = create_device_fingerprint_from_request(request)
            return f"fingerprint:{fingerprint}"
        except Exception as e:
            self.logger.warning(f"Failed to create device fingerprint: {e}")
            # Fallback to IP if fingerprint creation fails
            forwarded_for = request.headers.get("X-Forwarded-For")
            if forwarded_for:
                client_ip = forwarded_for.split(",")[0].strip()
            else:
                client_ip = request.client.host if request.client else "unknown"
            return f"ip:{client_ip}"
    
    def _is_authenticated(self, request: Request) -> bool:
        """Check if request is from an authenticated user"""
        try:
            if hasattr(request.state, 'user_context') and request.state.user_context:
                return request.state.user_context.get('user_id') is not None
        except Exception:
            pass
        return False
    
    async def _get_route_rate_limit(self, request: Request) -> Optional[Dict]:
        """
        Check if route has explicit rate limit decorator.
        Returns decorator metadata if present, None otherwise.
        """
        # Build registry on first request with lock to prevent race conditions
        if not self._registry_built:
            async with self._registry_lock:
                # Double-check after acquiring lock
                if not self._registry_built:
                    self._build_rate_limit_registry()
        
        # Match the request path against registered paths
        path = request.url.path
        
        # Direct match first
        if path in self._rate_limit_registry:
            return self._rate_limit_registry[path]
        
        # For path parameters, we need to match the pattern
        # FastAPI routes like /site/detail/team_members/{profile_id} need pattern matching
        for route_path, rate_limit in self._rate_limit_registry.items():
            if self._path_matches(path, route_path):
                return rate_limit
        
        return None
    
    def _path_matches(self, request_path: str, route_pattern: str) -> bool:
        """
        Check if a request path matches a route pattern.
        Handles FastAPI path parameters like {id}.
        """
        # Quick exact match
        if request_path == route_pattern:
            return True
        
        # Convert FastAPI pattern to regex pattern
        # /site/detail/{id} -> /site/detail/[^/]+
        import re
        pattern = route_pattern
        pattern = re.sub(r'\{[^}]+\}', r'[^/]+', pattern)  # Replace {param} with regex
        pattern = f'^{pattern}$'
        
        try:
            return bool(re.match(pattern, request_path))
        except Exception:
            return False
    
    async def _should_skip_rate_limit(self, request: Request) -> bool:
        """Determine if rate limiting should be skipped for this request"""
        path = request.url.path
        
        # Skip health checks and root endpoint
        if path in ["/", "/health", "/docs", "/redoc", "/openapi.json"]:
            return True
        
        # Skip static files
        if path.startswith("/static/") or path.startswith("/media/"):
            return True
        
        # Check if route has explicit exemption from rate limiting
        route_limit = await self._get_route_rate_limit(request)
        if route_limit and route_limit.get("exempt"):
            return True
        
        return False
    
    async def dispatch(self, request: Request, call_next):
        """Process request with rate limiting"""
        
        try:
            # Skip OPTIONS requests (CORS preflight)
            if request.method == "OPTIONS":
                return await call_next(request)
            
            # Skip rate limiting for certain endpoints
            if await self._should_skip_rate_limit(request):
                return await call_next(request)
            
            # Check if Redis is available
            redis_available = False
            try:
                redis_available = self.redis_available_checker and self.redis_available_checker()
            except Exception as e:
                self.logger.debug(f"Error checking Redis availability: {e}")
            
            if not redis_available:
                self.logger.debug("Redis not available, skipping rate limiting")
                return await call_next(request)
            
            # Get rate limiter
            rate_limiter = await self._get_rate_limiter()
            if not rate_limiter:
                self.logger.debug("Rate limiter not initialized, skipping rate limiting")
                return await call_next(request)
            
            # Get client identifier
            identifier = self._get_client_identifier(request)
            is_authenticated = self._is_authenticated(request)
            
            # IMPORTANT: Check daily cap FIRST for authenticated users (before per-minute limits)
            # This prevents users from being able to make rapid requests within a minute
            # before hitting their daily cap
            daily_cap_exceeded = False
            daily_cap_info = {}
            if is_authenticated and identifier.startswith("user:"):
                user_id = identifier.split(":", 1)[1]
                
                # Determine user tier (for now, all users are free tier)
                # TODO: Check user.tier from database
                daily_cap = RateLimitConfig.DAILY_CAP_FREE_TIER
                
                daily_cap_exceeded, daily_cap_info = await rate_limiter.check_daily_cap(
                    user_id, daily_cap
                )
                
                if daily_cap_exceeded:
                    self.logger.warning(
                        f"Daily cap exceeded for user {user_id} on {request.url.path}"
                    )
                    return JSONResponse(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        content={
                            "error": "daily_limit_exceeded",
                            "message": f"Daily request limit of {daily_cap_info['daily_total']} exceeded. Resets tomorrow.",
                            "daily_limit": daily_cap_info["daily_total"],
                            "daily_remaining": 0,
                            "reset_time": daily_cap_info.get("daily_reset", 0)
                        },
                        headers={
                            "X-Daily-Limit": str(daily_cap_info["daily_total"]),
                            "X-Daily-Remaining": "0",
                            "Retry-After": str(24 * 60 * 60),  # 24 hours
                            "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"
                        }
                    )
            
            # Check for explicit route decorator
            route_limit = await self._get_route_rate_limit(request)
            
            if route_limit and route_limit.get("requests") is not None:
                # Use explicit decorator limit
                max_requests = route_limit["requests"]
                window_seconds = route_limit.get("window", 60)
                
                # Apply authenticated multiplier if specified in decorator
                if is_authenticated and route_limit.get("authenticated_multiplier") is not None:
                    multiplier = route_limit.get("authenticated_multiplier")
                    max_requests = int(max_requests * multiplier)
            else:
                # Use default limit for routes without explicit decorator
                # Same limit for both authenticated and unauthenticated
                # Unauthenticated: tracked per device fingerprint (avoids shared IP issues)
                # Authenticated: tracked per user_id
                # Real scraping protection comes from pagination limits (4-5 pages for unauth)
                max_requests = RateLimitConfig.DEFAULT_LIMIT_PER_MINUTE
                window_seconds = 60
            
            # Check rate limit (include path so each endpoint has separate limit)
            endpoint_path = request.url.path
            is_limited, info = await rate_limiter.is_rate_limited(
                identifier, 
                max_requests, 
                window_seconds,
                endpoint_path
            )
            
            # Add rate limit headers to response (optional - can be disabled)
            def add_rate_limit_headers(response: Response):
                # Check if rate limit headers are enabled (disabled by default for better caching)
                if not RateLimitConfig.INCLUDE_RATE_LIMIT_HEADERS:
                    return response
                
                response.headers["X-RateLimit-Limit"] = str(info["total"])
                response.headers["X-RateLimit-Remaining"] = str(info["remaining"])
                response.headers["X-RateLimit-Reset"] = str(info["reset"])
                
                # Add daily cap headers for authenticated users
                if daily_cap_info:
                    response.headers["X-Daily-Limit"] = str(daily_cap_info.get("daily_total", 0))
                    response.headers["X-Daily-Remaining"] = str(daily_cap_info.get("daily_remaining", 0))
                
                # Prevent CloudFront from caching responses with rate limit headers
                # These headers are dynamic per-client and should never be cached
                existing_cache_control = response.headers.get("Cache-Control", "")
                if existing_cache_control:
                    # Append to existing Cache-Control
                    if "no-cache" not in existing_cache_control.lower():
                        response.headers["Cache-Control"] = f"{existing_cache_control}, no-cache=\"X-RateLimit-Limit,X-RateLimit-Remaining,X-RateLimit-Reset\""
                else:
                    # Set Cache-Control if not present
                    response.headers["Cache-Control"] = "no-cache=\"X-RateLimit-Limit,X-RateLimit-Remaining,X-RateLimit-Reset\""
                
                return response
            
            # If rate limited, return 429 error
            if is_limited:
                self.logger.warning(
                    f"Rate limit exceeded for {identifier} on {request.url.path}"
                )
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "error": "rate_limit_exceeded",
                        "message": "Too many requests. Please slow down.",
                        "retry_after": info["retry_after"]
                    },
                    headers={
                        "X-RateLimit-Limit": str(info["total"]),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(info["reset"]),
                        "Retry-After": str(info["retry_after"]),
                        # Prevent CloudFront from caching 429 responses
                        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"
                    }
                )
            
            # Process request
            response = await call_next(request)
            
            # Add rate limit headers to successful response
            response = add_rate_limit_headers(response)
            
            return response
            
        except Exception as e:
            # If anything fails in rate limiting, fail open (allow request)
            self.logger.error(f"Rate limiting error: {e}", exc_info=True)
            return await call_next(request)
