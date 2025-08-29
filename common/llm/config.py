import os
import logging
import boto3
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class LLMConfig:
    """Configuration manager for LLM API keys and settings."""
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        """Singleton pattern to ensure only one instance exists."""
        if cls._instance is None:
            cls._instance = super(LLMConfig, cls).__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize the configuration manager."""
        if self._initialized:
            return
            
        self.api_keys = {}
        self.default_model = os.environ.get("KITSA_DEFAULT_LLM_MODEL", "groq/llama3-70b-8192")
        self._initialized = True
        
    def load_from_ssm(self, stage: str = None, aws_region: str = None):
        try:
            # Create SSM client
            ssm = boto3.client('ssm', region_name=aws_region)
    
            if not stage:
                logger.error("Stage is not provided. Cannot load LLM configuration.")
                raise ValueError("Stage is required to load LLM configuration.")

            # Helper function to get a single parameter value
            def get_ssm_parameter(param_name):
                response = ssm.get_parameter(
                    Name=param_name,
                    WithDecryption=True  # Decrypt SecureString parameters
                )
                return response['Parameter']['Value']
            
            # Get individual parameters
            try:
                os.environ['ANTHROPIC_API_KEY'] = get_ssm_parameter(f"/kitsa/{stage}/anthropic/api_key")
            except Exception as e:
                logger.warning(f"Failed to load Anthropic API key: {str(e)}")
            
            try:
                os.environ['OPENAI_API_KEY'] = get_ssm_parameter(f"/kitsa/{stage}/openai/api_key")
            except Exception as e:
                logger.warning(f"Failed to load OpenAI API key: {str(e)}")
            
            try:
                os.environ['GROQ_API_KEY'] = get_ssm_parameter(f"/kitsa/{stage}/groq/api_key")
            except Exception as e:
                logger.warning(f"Failed to load Groq API key: {str(e)}")
            
            try:
                os.environ['HUGGINGFACE_API_KEY'] = get_ssm_parameter(f"/kitsa/{stage}/huggingface/api_key")
            except Exception as e:
                logger.warning(f"Failed to load HuggingFace API key: {str(e)}")
            
            try:
                os.environ['WEBSITE_MAP_NLQ_LLM_MODEL'] = get_ssm_parameter(f"/kitsa/{stage}/website/map/nlq/llm_model")
            except Exception as e:
                logger.warning(f"Failed to load default Website Map NLQ LLM model: {str(e)}")

            try:
                os.environ['PERPLEXITY_API_KEY'] = get_ssm_parameter(f"/kitsa/{stage}/perplexity/api_key")
            except Exception as e:
                logger.warning(f"Failed to load Perplexity API key: {str(e)}")

            logger.info(f"Loaded LLM configuration parameters from SSM")
            
        except Exception as e:
            logger.error(f"Error loading LLM config from SSM: {str(e)}", exc_info=True)
            raise


# Create a singleton instance
llm_config = LLMConfig()

# Function to initialize configuration
def initialize_llm_config():
    """Initialize LLM configuration from AWS SSM."""
    from common.utils.config_settings import get_settings
    settings = get_settings()
    
    llm_config.load_from_ssm(stage=settings.STAGE, aws_region=settings.ENV_REGION)
    return llm_config