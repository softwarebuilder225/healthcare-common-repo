"""
Auto Token Refresh Middleware Configuration

Provides environment-specific settings for the auto token refresh middleware.
"""

import os
from typing import List, Optional
from pydantic import Field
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
    
    class Config:
        env_file = ".env"
        case_sensitive = True

# Global settings instance
auto_refresh_settings = AutoRefreshSettings()

# Environment-specific configurations
class AutoRefreshEnvironmentConfig:
    """Environment-specific auto refresh configurations."""
    
    DEVELOPMENT = {
        "refresh_window_seconds": 300,  # 5 minutes
        "debug": True,
        "enabled": True
    }
    
    STAGING = {
        "refresh_window_seconds": 300,  # 5 minutes  
        "debug": False,
        "enabled": True
    }
    
    PRODUCTION = {
        "refresh_window_seconds": 300,  # 5 minutes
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