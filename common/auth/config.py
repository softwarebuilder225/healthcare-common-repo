"""
Auto Token Refresh Middleware Configuration

Provides environment-specific settings for the auto token refresh middleware.
"""

import os
from typing import List, Optional, Dict, Any
from pydantic import ConfigDict, Field
from pydantic_settings import BaseSettings

class AutoRefreshSettings(BaseSettings):
    """Settings for auto token refresh middleware."""
    
    # Token refresh window (seconds before expiration to trigger refresh)
    AUTO_REFRESH_WINDOW_SECONDS: int = Field(
        default=300,  # 5 minutes
        description="Time before token expiration to trigger auto-refresh"
    )
    
    # Enable/disable auto refresh globally
    AUTO_REFRESH_ENABLED: bool = Field(
        default=True,
        description="Whether to enable automatic token refresh"
    )
    
    # Paths to exclude from auto-refresh
    AUTO_REFRESH_EXCLUDED_PATHS: List[str] = Field(
        default=[
            "/auth/login",
            "/auth/register", 
            "/auth/refresh",
            "/auth/logout",
            "/auth/oauth",
            "/auth/auth-status",  # Add our new endpoint
            "/docs",
            "/redoc", 
            "/openapi.json",
            "/health",
            "/",
            "/favicon.ico"
        ],
        description="List of paths to exclude from auto token refresh"
    )
    
    # Debug mode for auto refresh (additional logging)
    AUTO_REFRESH_DEBUG: bool = Field(
        default=False,
        description="Enable debug logging for auto refresh middleware"
    )
    
    # Minimum time remaining before refresh (prevent too frequent refreshes)
    AUTO_REFRESH_MIN_TIME_REMAINING: int = Field(
        default=60,  # 1 minute
        description="Minimum time remaining before allowing auto-refresh"
    )
    
    model_config = ConfigDict(env_file=".env", case_sensitive=True)

# Global settings instance
auto_refresh_settings = AutoRefreshSettings()

# Token Configuration Constants
class TokenConstants:
    """Constants for token configuration."""
    
    # Token lifespans
    ACCESS_TOKEN_EXPIRE_MINUTES = 120     # 120 minutes - short lived
    REFRESH_TOKEN_EXPIRE_DAYS = 7         # 7 days - longer lived
    
    # Refresh window (seconds before expiration to trigger refresh)
    DEFAULT_REFRESH_WINDOW_SECONDS = 15 * 60  # 15 minutes

    # Minimum time remaining before allowing refresh (prevent spam)
    MIN_TIME_REMAINING_SECONDS = 5 * 60   # 5 minutes

    # Token validation constants
    TOKEN_DECODE_LEEWAY_SECONDS = 10      # Allow 10 seconds clock skew
    
    # Response constants
    AUTH_SUCCESS_MESSAGE = "User authenticated"
    AUTH_REFRESH_SUCCESS_MESSAGE = "Authentication successful - token refreshed"
    AUTH_FAILED_MESSAGE = "Authentication failed"
    
    # Status constants for token validation
    class TokenStatus:
        VALID = "valid"
        NEEDS_REFRESH = "needs_refresh"
        EXPIRED = "expired"
        INVALID = "invalid"
    
    # Refresh reasons
    class RefreshReason:
        MISSING_ACCESS_TOKEN = "missing_access_token"
        ACCESS_TOKEN_EXPIRED = "access_token_expired"
        INVALID_ACCESS_TOKEN = "invalid_access_token"
        PROACTIVE_REFRESH = "proactive_refresh"
        FORCE_REFRESH = "force_refresh"

# Environment-specific configurations
class AutoRefreshEnvironmentConfig:
    """Environment-specific auto refresh configurations."""
    
    DEVELOPMENT = {
        "refresh_window_seconds": TokenConstants.DEFAULT_REFRESH_WINDOW_SECONDS,
        "debug": True,
        "enabled": True
    }
    
    STAGING = {
        "refresh_window_seconds": TokenConstants.DEFAULT_REFRESH_WINDOW_SECONDS,
        "debug": False,
        "enabled": True
    }
    
    PRODUCTION = {
        "refresh_window_seconds": TokenConstants.DEFAULT_REFRESH_WINDOW_SECONDS,
        "debug": False,
        "enabled": True
    }
    
    @classmethod
    def get_config(cls, environment: str) -> dict:
        """Get configuration for specific environment."""
        return getattr(cls, environment.upper(), cls.DEVELOPMENT)

def get_auto_refresh_config(environment: Optional[str] = None) -> dict:
    """
    Get auto refresh configuration for current environment.
    
    Args:
        environment: Environment name (development, staging, production)
                    If None, uses AUTO_REFRESH_* env vars or defaults
    
    Returns:
        Dict with auto refresh configuration
    """
    if environment:
        # Use environment-specific config
        env_config = AutoRefreshEnvironmentConfig.get_config(environment)
        return {
            "refresh_window_seconds": env_config["refresh_window_seconds"],
            "excluded_paths": auto_refresh_settings.AUTO_REFRESH_EXCLUDED_PATHS,
            "enabled": env_config["enabled"],
            "debug": env_config["debug"]
        }
    else:
        # Use settings from environment variables or defaults
        return {
            "refresh_window_seconds": auto_refresh_settings.AUTO_REFRESH_WINDOW_SECONDS,
            "excluded_paths": auto_refresh_settings.AUTO_REFRESH_EXCLUDED_PATHS,
            "enabled": auto_refresh_settings.AUTO_REFRESH_ENABLED,
            "debug": auto_refresh_settings.AUTO_REFRESH_DEBUG
        }

# Quick access functions
def is_auto_refresh_enabled() -> bool:
    """Check if auto refresh is enabled."""
    return auto_refresh_settings.AUTO_REFRESH_ENABLED

def get_refresh_window() -> int:
    """Get the token refresh window in seconds."""
    return auto_refresh_settings.AUTO_REFRESH_WINDOW_SECONDS

def get_excluded_paths() -> List[str]:
    """Get list of paths excluded from auto refresh."""
    return auto_refresh_settings.AUTO_REFRESH_EXCLUDED_PATHS

def is_debug_enabled() -> bool:
    """Check if debug mode is enabled for auto refresh."""
    return auto_refresh_settings.AUTO_REFRESH_DEBUG

def get_token_refresh_window() -> int:
    """Get the configured token refresh window in seconds."""
    return get_refresh_window()

# Helper functions for the auth handler
def get_auth_config() -> Dict[str, Any]:
    """Get complete auth configuration for the handler."""
    return {
        "refresh_window_seconds": get_refresh_window(),
        "min_time_remaining": auto_refresh_settings.AUTO_REFRESH_MIN_TIME_REMAINING,
        "debug_enabled": is_debug_enabled(),
        "auto_refresh_enabled": is_auto_refresh_enabled()
    }