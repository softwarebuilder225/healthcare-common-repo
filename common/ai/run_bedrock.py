import boto3
import logging
from typing import Optional

from botocore.config import Config
from botocore.exceptions import ClientError
from common.utils.config_settings import get_settings


logger = logging.getLogger(__name__)

# Maps full ModelProvider values to bare Bedrock model IDs
_BEDROCK_PREFIX = "bedrock/"


def _resolve_model_id(model_name: str) -> str:
    """Strip the 'bedrock/' prefix if present, returning the bare Bedrock model ID."""
    if model_name.startswith(_BEDROCK_PREFIX):
        return model_name[len(_BEDROCK_PREFIX):]
    return model_name


def invoke_bedrock_model(
    model_name: str,
    system_prompt: str,
    input_prompt: str,
    region_name: Optional[str] = None,
    max_tokens: int = 8192,
    temperature: float = 0.0,
    **kwargs,
) -> Optional[str]:
    """
    Invoke an AWS Bedrock model using the Converse API.

    Args:
        model_name (str): Full model name, e.g. "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0"
                          or the bare Bedrock model ID.
        system_prompt (str): System message for context.
        input_prompt (str): The user's input prompt.
        region_name (str): AWS region where Bedrock is available.
        max_tokens (int): Maximum number of tokens in the response.
        temperature (float): Sampling temperature (0.0–1.0).
        **kwargs: Reserved for future inference parameters.

    Returns:
        str: The model's response text.
    """
    if not model_name:
        raise ValueError("Bedrock model name is required")
    if not system_prompt:
        raise ValueError("System prompt is required")
    if not input_prompt:
        raise ValueError("Input prompt is required")

    if region_name is None:
        region_name = get_settings().ENV_REGION
    model_id = _resolve_model_id(model_name)
    client = boto3.client(
        "bedrock-runtime",
        region_name=region_name,
        config=Config(
            read_timeout=300,
            connect_timeout=30,
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )

    try:
        response = client.converse(
            modelId=model_id,
            system=[{"text": system_prompt}],
            messages=[
                {"role": "user", "content": [{"text": input_prompt}]},
            ],
            inferenceConfig={
                "maxTokens": max_tokens,
                "temperature": temperature,
            },
        )

        content = response["output"]["message"]["content"]
        result = "".join(block["text"] for block in content if "text" in block).strip()
        logger.debug("Bedrock response received, length=%d", len(result))
        return result

    except ClientError as e:
        logger.error("Bedrock ClientError: %s", e)
        raise
    except Exception as e:
        logger.error("Error during Bedrock model invocation: %s", e)
        raise
