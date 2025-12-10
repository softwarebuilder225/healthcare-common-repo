"""
Common Security Module

This module provides security-related utilities and middleware for FastAPI applications.
"""

from .security_headers_middleware import (
    SecurityHeadersMiddleware,
    SecurityHeadersConfig,
    add_clear_site_data_header,
    create_security_middleware,
    get_security_headers_for_cors
)

from .rate_limiter import (
    RateLimitMiddleware,
    RateLimitConfig,
    RateLimiter
)

from .rate_limit_decorator import (
    with_rate_limit,
    no_rate_limit
)

from .bot_detector import (
    BotDetectionMiddleware,
    BotDetectionConfig,
    BotDetector
)

from .auth_context_middleware import (
    AuthContextMiddleware
)

__all__ = [
    "SecurityHeadersMiddleware",
    "SecurityHeadersConfig", 
    "add_clear_site_data_header",
    "create_security_middleware",
    "get_security_headers_for_cors",
    "RateLimitMiddleware",
    "RateLimitConfig",
    "RateLimiter",
    "with_rate_limit",
    "no_rate_limit",
    "BotDetectionMiddleware",
    "BotDetectionConfig",
    "BotDetector",
    "AuthContextMiddleware"
]