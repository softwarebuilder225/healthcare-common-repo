import os
import logging

logger = logging.getLogger(__name__)

# Global singleton instance
_ai_settings_instance = None

class AISettings:
    def __init__(self):
        # settings for protocol generation
        self.OPENAI_MODEL_NAME          = 'gpt-5-mini-2025-08-07'
        
        # Log the final configuration
        logger.info(f"AI Settings initialized successfully with OPENAI_MODEL_NAME={self.OPENAI_MODEL_NAME}")

def get_ai_settings() -> AISettings:
    """
    Get the ai settings instance - creates it if needed.
    This is a true singleton pattern that will return the same instance
    across different imports and modules.
    """
    global _ai_settings_instance
    if _ai_settings_instance is None:
        _ai_settings_instance = AISettings()
    return _ai_settings_instance

def clear_ai_settings_cache():
    """Clear AI settings cache to reload from environment variables"""
    global _ai_settings_instance
    _ai_settings_instance = None