import tiktoken
from typing import Any, Optional, Tuple
import boto3
from botocore.config import Config
import logging
from transformers import GPT2TokenizerFast
from .config_settings import get_settings

settings = get_settings()

# default tokenizer to get a approximation of token count
tokenizer = GPT2TokenizerFast.from_pretrained("gpt2")

logger = logging.getLogger(__name__)

def openai_count_tokens(text: str, model: str = "gpt-3.5-turbo") -> int:
    """Count tokens in text using tiktoken"""
    try:
        encoding = tiktoken.encoding_for_model(model)
        return len(encoding.encode(text))
    except:
        # Fallback estimation
        return len(text.split()) * 1.3


def estimate_appr_token_count(text: str) -> int:
    return len(tokenizer.encode(text))


def get_bedrock_model_config(model_path: str) -> Tuple[bool, Optional[Any]]:
    """
    Check if the model is a Bedrock model and return configuration if it is.
    
    Args:
        model_path: The model path/identifier (e.g., "bedrock:anthropic.claude-v2")
        region: AWS region for Bedrock client (e.g., "us-east-1")
    
    Returns:
        Tuple of (is_bedrock: bool, bedrock_model: Optional[BedrockConverseModel])
        - If model is Bedrock: (True, BedrockConverseModel instance)
        - If model is not Bedrock: (False, None)
    
    Example:
        >>> is_bedrock, bedrock_model = get_bedrock_model_config(model_path, "us-east-1")
        >>> if is_bedrock:
        >>>     agent = Agent(model=bedrock_model, ...)
        >>> else:
        >>>     agent = Agent(model=model_path, ...)
    """
    if "bedrock" not in model_path:
        return False, None
    
    try:
        from pydantic_ai.models.bedrock import BedrockConverseModel
        from pydantic_ai.providers.bedrock import BedrockProvider

        region = settings.ENV_REGION
        
        bedrock_model_name = model_path.replace("bedrock:", "")
        logger.info(f"Configuring Bedrock model: {bedrock_model_name}, region: {region}")
        
        bedrock_client = boto3.client(
            'bedrock-runtime',
            region_name=region,
            config=Config(
                read_timeout=300,
                connect_timeout=30,
                retries={'max_attempts': 3, 'mode': 'standard'}
            )
        )
        bedrock_model = BedrockConverseModel(
            model_name=bedrock_model_name,
            provider=BedrockProvider(bedrock_client=bedrock_client),
        )
        
        return True, bedrock_model
        
    except Exception as e:
        logger.error(f"Error configuring Bedrock model: {e}", exc_info=True)
        return False, None
