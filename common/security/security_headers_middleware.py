"""
Comprehensive Security Headers Middleware for FastAPI

This middleware provides enterprise-grade security headers to protect against
common web vulnerabilities including XSS, clickjacking, MIME-type sniffing,
protocol downgrade attacks, and cross-origin data leaks.

Features:
- HSTS (Strict Transport Security)
- Content Security Policy (CSP)
- XSS Protection
- Clickjacking Protection
- MIME-type Sniffing Prevention
- Permissions Policy
- Cross-Origin Protection
- Referrer Policy Control
- Clear-Site-Data utility for logout
"""

import logging
from typing import Optional
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

logger = logging.getLogger(__name__)


# Centralized list of all security headers that this middleware can set
# This ensures consistency across CORS expose_headers and other configurations
SECURITY_HEADERS = [
    "Strict-Transport-Security",
    "Content-Security-Policy", 
    "X-XSS-Protection",
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Permissions-Policy",
    "X-Permitted-Cross-Domain-Policies",
    "Cross-Origin-Embedder-Policy",
    "Cross-Origin-Opener-Policy",
    "Cross-Origin-Resource-Policy", 
    "Referrer-Policy",
    "Server"
]


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Comprehensive security headers middleware for FastAPI applications.
    
    Adds multiple security headers to all responses to protect against:
    - Cross-Site Scripting (XSS)
    - Clickjacking attacks
    - MIME-type sniffing
    - Protocol downgrade attacks
    - Cross-origin data leaks
    - Information disclosure
    """
    
    def __init__(
        self,
        app: ASGIApp,
        enable_hsts: bool = True,
        hsts_max_age: int = 31536000,  # 1 year
        hsts_include_subdomains: bool = True,
        hsts_preload: bool = True,
        csp_policy: Optional[str] = None,
        permissions_policy: Optional[str] = None,
        referrer_policy: str = "strict-origin-when-cross-origin",
        enable_coep: bool = True,
        enable_coop: bool = True,
        enable_corp: bool = True,
        server_header: str = "Kitsa",
        remove_server_info: bool = True
    ):
        """
        Initialize the security headers middleware.
        
        Args:
            app: FastAPI application
            enable_hsts: Enable Strict-Transport-Security header
            hsts_max_age: HSTS max-age in seconds
            hsts_include_subdomains: Include subdomains in HSTS
            hsts_preload: Enable HSTS preload
            csp_policy: Custom Content Security Policy (uses default if None)
            permissions_policy: Custom Permissions Policy (uses default if None)
            referrer_policy: Referrer policy value
            enable_coep: Enable Cross-Origin-Embedder-Policy
            enable_coop: Enable Cross-Origin-Opener-Policy
            enable_corp: Enable Cross-Origin-Resource-Policy
            server_header: Custom server header value (default: "Kitsa")
            remove_server_info: Remove server information disclosure headers
        """
        super().__init__(app)
        self.enable_hsts = enable_hsts
        self.hsts_max_age = hsts_max_age
        self.hsts_include_subdomains = hsts_include_subdomains
        self.hsts_preload = hsts_preload
        self.csp_policy = csp_policy or self._get_default_csp_policy()
        self.permissions_policy = permissions_policy or self._get_default_permissions_policy()
        self.referrer_policy = referrer_policy
        self.enable_coep = enable_coep
        self.enable_coop = enable_coop
        self.enable_corp = enable_corp
        self.server_header = server_header
        self.remove_server_info = remove_server_info
    
    async def dispatch(self, request: Request, call_next):
        """Process the request and add security headers to the response."""
        response = await call_next(request)
        
        # Remove server information disclosure headers
        if self.remove_server_info:
            self._remove_server_information_headers(response)
        
        # 1. Strict-Transport-Security (HSTS) - Enforces HTTPS connections
        if self.enable_hsts and self._is_secure_request(request):
            hsts_value = f"max-age={self.hsts_max_age}"
            if self.hsts_include_subdomains:
                hsts_value += "; includeSubDomains"
            if self.hsts_preload:
                hsts_value += "; preload"
            response.headers["Strict-Transport-Security"] = hsts_value
        
        # 2. Content-Security-Policy (CSP) - Comprehensive XSS and injection protection
        response.headers["Content-Security-Policy"] = self.csp_policy
        
        # 3. X-XSS-Protection - Legacy browser protection against reflective XSS
        response.headers["X-XSS-Protection"] = "1; mode=block"
        
        # 4. X-Content-Type-Options - Prevent MIME-type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        
        # 5. X-Frame-Options - Prevent clickjacking (redundant with CSP but good for legacy)
        response.headers["X-Frame-Options"] = "DENY"
        
        # 6. Permissions-Policy - Control access to browser features
        response.headers["Permissions-Policy"] = self.permissions_policy
        
        # 7. X-Permitted-Cross-Domain-Policies - Restrict Adobe Flash/PDF
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"
        
        # 8. Cross-Origin-Embedder-Policy (COEP) - Prevent cross-origin data leaks
        if self.enable_coep:
            response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
        
        # 9. Cross-Origin-Opener-Policy (COOP) - Additional isolation
        if self.enable_coop:
            response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        
        # 10. Cross-Origin-Resource-Policy (CORP) - Control resource sharing
        if self.enable_corp:
            response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        
        # 11. Referrer-Policy - Control referrer information sharing
        response.headers["Referrer-Policy"] = self.referrer_policy
        
        # 12. Server header obfuscation - Prevent server information disclosure
        if self.server_header:
            response.headers["Server"] = self.server_header
        
        return response
    
    def get_enabled_security_headers(self) -> list[str]:
        """
        Get list of security headers that are actually enabled based on current configuration.
        This is useful for CORS expose_headers configuration.
        
        Returns:
            List of header names that will be set by this middleware
        """
        enabled_headers = [
            "Content-Security-Policy",      # Always enabled
            "X-XSS-Protection",            # Always enabled
            "X-Content-Type-Options",      # Always enabled
            "X-Frame-Options",             # Always enabled
            "Permissions-Policy",          # Always enabled
            "X-Permitted-Cross-Domain-Policies",  # Always enabled
            "Referrer-Policy",             # Always enabled
        ]
        
        # Conditionally enabled headers
        if self.enable_hsts:
            enabled_headers.append("Strict-Transport-Security")
        
        if self.enable_coep:
            enabled_headers.append("Cross-Origin-Embedder-Policy")
            
        if self.enable_coop:
            enabled_headers.append("Cross-Origin-Opener-Policy")
            
        if self.enable_corp:
            enabled_headers.append("Cross-Origin-Resource-Policy")
            
        if self.server_header:
            enabled_headers.append("Server")
            
        return enabled_headers
    
    def _remove_server_information_headers(self, response: Response):
        """
        Remove or obfuscate headers that might disclose server information.
        
        This prevents information disclosure that could help attackers
        understand the server stack and develop targeted attacks.
        """
        # Headers that commonly disclose server information
        headers_to_remove = [
            "server",           # Web server information (nginx, apache, etc.)
            "x-powered-by",     # Framework/language information (PHP, ASP.NET, etc.)
            "x-aspnet-version", # ASP.NET version
            "x-aspnetmvc-version", # ASP.NET MVC version
            "x-generator",      # CMS/generator information
            "x-drupal-cache",   # Drupal information
            "x-varnish",        # Varnish cache information
            "via",              # Proxy server information
            "x-cache",          # Cache server information
            "x-cache-status",   # Cache status information
            "x-served-by",      # Server identification
            "x-timer",          # Server timing information
            "x-runtime",        # Application runtime information
            "x-request-id",     # Internal request tracking (optional removal)
            "x-correlation-id", # Internal correlation tracking (optional removal)
        ]
        
        # Remove information disclosure headers (case-insensitive)
        for header_name in list(response.headers.keys()):
            if header_name.lower() in headers_to_remove:
                del response.headers[header_name]
        
        # Note: We'll set a generic "Server" header later in the main dispatch method
    
    def _is_secure_request(self, request: Request) -> bool:
        """Check if the request is over HTTPS or behind a secure proxy."""
        return (
            request.url.scheme == "https" or
            request.headers.get("x-forwarded-proto") == "https" or
            request.headers.get("x-forwarded-ssl") == "on"
        )
    
    def _get_default_csp_policy(self) -> str:
        """Get the default Content Security Policy."""
        return (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' https:; "
            "connect-src 'self' https:; "
            "media-src 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "upgrade-insecure-requests"
        )
    
    def _get_default_permissions_policy(self) -> str:
        """Get the default Permissions Policy."""
        return (
            "accelerometer=(), "
            "ambient-light-sensor=(), "
            "autoplay=(), "
            "battery=(), "
            "camera=(), "
            "cross-origin-isolated=(), "
            "display-capture=(), "
            "document-domain=(), "
            "encrypted-media=(), "
            "execution-while-not-rendered=(), "
            "execution-while-out-of-viewport=(), "
            "fullscreen=(), "
            "geolocation=(), "
            "gyroscope=(), "
            "magnetometer=(), "
            "microphone=(), "
            "midi=(), "
            "navigation-override=(), "
            "payment=(), "
            "picture-in-picture=(), "
            "publickey-credentials-get=(), "
            "screen-wake-lock=(), "
            "sync-xhr=(), "
            "usb=(), "
            "web-share=(), "
            "xr-spatial-tracking=()"
        )


class SecurityHeadersConfig:
    """Configuration presets for different security requirements."""
    
    @staticmethod
    def get_strict_config() -> dict:
        """Get strict security configuration for high-security applications."""
        return {
            "enable_hsts": True,
            "hsts_max_age": 63072000,  # 2 years
            "hsts_include_subdomains": True,
            "hsts_preload": True,
            "csp_policy": (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self'; "
                "img-src 'self' data:; "
                "font-src 'self'; "
                "connect-src 'self'; "
                "media-src 'self'; "
                "object-src 'none'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'; "
                "upgrade-insecure-requests"
            ),
            "referrer_policy": "no-referrer",
            "enable_coep": True,
            "enable_coop": True,
            "enable_corp": True,
            "server_header": "Kitsa",  # Generic server name
            "remove_server_info": True
        }
    
    @staticmethod
    def get_balanced_config() -> dict:
        """Get balanced security configuration for most applications."""
        return {
            "enable_hsts": True,
            "hsts_max_age": 31536000,  # 1 year
            "hsts_include_subdomains": True,
            "hsts_preload": True,
            "referrer_policy": "strict-origin-when-cross-origin",
            "enable_coep": False,  # May break some integrations
            "enable_coop": True,
            "enable_corp": True,
            "server_header": "Kitsa",  # Generic server name
            "remove_server_info": True
        }
    
    @staticmethod
    def get_development_config() -> dict:
        """Get development-friendly configuration."""
        return {
            "enable_hsts": False,  # Don't enforce HSTS in development
            "csp_policy": (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                "style-src 'self' 'unsafe-inline'; "
                "img-src 'self' data: https: http:; "
                "font-src 'self' https: data:; "
                "connect-src 'self' https: http: ws: wss:; "
                "media-src 'self'; "
                "object-src 'none'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            ),
            "enable_coep": False,
            "enable_coop": False,
            "enable_corp": False,
            "server_header": "Kitsa-Dev",  # Distinguish dev environment
            "remove_server_info": False  # Keep server info in dev for debugging
        }


# Utility functions for additional security features

def add_clear_site_data_header(response: Response, data_types: Optional[list] = None) -> Response:
    """
    Add Clear-Site-Data header to response for secure logout.
    
    Args:
        response: FastAPI response object
        data_types: List of data types to clear (default: all)
    
    Returns:
        Response with Clear-Site-Data header added
    
    Example usage in logout route:
        response = JSONResponse({"message": "Logged out successfully"})
        add_clear_site_data_header(response)
        return response
    """
    if data_types is None:
        data_types = ["cache", "cookies", "storage", "executionContexts"]
    
    clear_data_value = ", ".join(f'"{data_type}"' for data_type in data_types)
    response.headers["Clear-Site-Data"] = clear_data_value
    return response


def create_security_middleware(
    app: ASGIApp,
    environment: str = "prd",
    custom_config: Optional[dict] = None
) -> SecurityHeadersMiddleware:
    """
    Create security middleware with environment-specific configuration.
    
    Args:
        app: FastAPI application
        environment: Environment name (dev, stg, prd)
        custom_config: Custom configuration to override defaults
    
    Returns:
        Configured SecurityHeadersMiddleware instance
    """
    if environment == "dev":
        config = SecurityHeadersConfig.get_development_config()
    else:  # Both stg and prd use identical strict configuration
        config = SecurityHeadersConfig.get_strict_config()
    
    # Override with custom config if provided
    if custom_config:
        config.update(custom_config)
    
    return SecurityHeadersMiddleware(app, **config)


def create_security_middleware(
    app: ASGIApp,
    environment: str = "prd",
    custom_config: Optional[dict] = None
) -> SecurityHeadersMiddleware:
    """
    Create security middleware with environment-specific configuration.
    
    Args:
        app: FastAPI application
        environment: Environment name (dev, stg, prd)
        custom_config: Custom configuration to override defaults
    
    Returns:
        Configured SecurityHeadersMiddleware instance
    """
    if environment == "dev":
        config = SecurityHeadersConfig.get_development_config()
    else:  # Both stg and prd use identical strict configuration
        config = SecurityHeadersConfig.get_strict_config()
    
    # Override with custom config if provided
    if custom_config:
        config.update(custom_config)
    
    return SecurityHeadersMiddleware(app, **config)


def get_security_headers_for_cors(environment: str = "prd", custom_config: Optional[dict] = None) -> list[str]:
    """
    Get list of security headers that should be exposed in CORS configuration.
    
    This function creates a temporary middleware instance to determine which headers
    would be enabled, then returns the list for use in CORS expose_headers.
    
    Args:
        environment: Environment name (dev, stg, prd)
        custom_config: Custom configuration to override defaults
        
    Returns:
        List of security header names for CORS expose_headers
        
    Example:
        # In your FastAPI main.py
        from common.security import get_security_headers_for_cors
        
        security_headers = get_security_headers_for_cors(environment="dev")
        app.add_middleware(
            CORSMiddleware,
            expose_headers=[
                "Set-Cookie",
                # ... other headers ...
            ] + security_headers
        )
    """
    # Get the appropriate config
    if environment == "dev":
        config = SecurityHeadersConfig.get_development_config()
    else:
        config = SecurityHeadersConfig.get_strict_config()
    
    # Override with custom config if provided
    if custom_config:
        config.update(custom_config)
    
    # Create a temporary middleware instance to get enabled headers
    # We use a dummy app since we only need the configuration
    temp_middleware = SecurityHeadersMiddleware(None, **config)
    return temp_middleware.get_enabled_security_headers()


# Export main classes and functions
__all__ = [
    "SecurityHeadersMiddleware",
    "SecurityHeadersConfig", 
    "add_clear_site_data_header",
    "create_security_middleware",
    "get_security_headers_for_cors",
    "SECURITY_HEADERS"
]