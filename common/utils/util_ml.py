import tiktoken
from functools import lru_cache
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


@lru_cache(maxsize=None)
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


def build_model_settings(
    model_path: str,
    max_output_tokens: Optional[int],
    temperature: float,
    thinking_budget_tokens: Optional[int] = None,
    has_structured_output: bool = False,
) -> dict:
    """
    Build the ``model_settings`` dict for a pydantic-ai agent run.

    Rules applied here (Bedrock + Anthropic Claude):
    - ``temperature`` is forced to ``1`` when extended thinking is enabled
      (Bedrock validation requirement).
    - ``bedrock_additional_model_requests_fields`` is added for Bedrock models
      when ``thinking_budget_tokens`` is set.
    - Thinking is **disabled** when ``has_structured_output=True`` because
      pydantic-ai forces ``tool_choice`` for Pydantic ``output_type`` models,
      and Bedrock/Claude reject that combination (ValidationException).

    For non-Bedrock models, ``thinking_budget_tokens`` is silently ignored
    (Anthropic direct API uses a different mechanism).

    Args:
        model_path:            Agent model path (e.g. ``"bedrock:us.anthropic.claude-sonnet-4-6"``).
        max_output_tokens:     Token budget for the model response.
        temperature:           Sampling temperature from agent config.
        thinking_budget_tokens: Optional extended-thinking token budget.
        has_structured_output: Pass ``True`` when the agent uses a Pydantic
                               ``output_type`` — thinking is suppressed to avoid
                               the forced-tool_choice conflict.

    Returns:
        Dict ready to pass as ``model_settings=`` to ``agent.run()`` /
        ``AGUIAdapter.dispatch_request()``.
    """
    settings: dict = {
        "max_tokens": max_output_tokens,
        "temperature": temperature,
        # Prompt caching — pydantic-ai adds cache_control to the last system
        # prompt block and last tool definition. Reduces cost by ~90% for
        # repeated system prompt + tool schemas across conversation turns.
        "anthropic_cache_instructions": True,
        "anthropic_cache_tool_definitions": True,
    }

    is_bedrock, _ = get_bedrock_model_config(model_path)
    if thinking_budget_tokens and not has_structured_output:
        # Bedrock/Claude requires max_tokens > thinking.budget_tokens.
        # Add thinking budget + output budget so both fit within the limit.
        if max_output_tokens and max_output_tokens <= thinking_budget_tokens:
            settings["max_tokens"] = thinking_budget_tokens + max_output_tokens

        # Bedrock requires temperature=1 when extended thinking is enabled
        settings["temperature"] = 1
        if is_bedrock:
            settings["bedrock_additional_model_requests_fields"] = {
                "thinking": {"type": "enabled", "budget_tokens": thinking_budget_tokens}
            }

    return settings
