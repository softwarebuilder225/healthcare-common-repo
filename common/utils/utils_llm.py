import os
import asyncio
from enum import Enum
from logging import getLogger
from common.utils.config_settings import get_settings
from common.ai.run_openai import invoke_openai_model
from common.ai.run_bedrock import invoke_bedrock_model


logger = getLogger(__name__)


class ModelProvider(Enum):
    BEDROCK_CLAUDE_SONNET_4_5 = "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    BEDROCK_CLAUDE_SONNET_4_6 = "bedrock/us.anthropic.claude-sonnet-4-6"
    OPENAI_GPT5_MINI = "gpt-5-mini"


def _is_bedrock_model(model_name: str) -> bool:
    return model_name.startswith("bedrock/")


class LLMClient:
    """
    A general-purpose client to interact with various language models.
    Routes requests to AWS Bedrock or OpenAI based on the model name prefix:
      - "bedrock/..."  -> AWS Bedrock via boto3 Converse API
      - anything else  -> OpenAI via openai SDK
    """

    def __init__(
        self,
        model_name: str = None,
        api_key: str = None,
        temperature: float = 0.0,
        max_tokens: int = 8192,
        region_name: str = None,
        **kwargs,
    ):
        """
        Args:
            model_name (str): Model name or ModelProvider value. Bedrock models must be
                              prefixed with "bedrock/". Defaults to settings.DEFAULT_LLM_MODEL.
            api_key (str, optional): OpenAI API key. Falls back to OPENAI_API_KEY env var.
            temperature (float): Sampling temperature (0.0–1.0).
            max_tokens (int): Maximum tokens in the response.
            region_name (str): AWS region for Bedrock calls.
        """
        settings = get_settings()
        self.model_name = model_name or settings.DEFAULT_LLM_MODEL
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.region_name = region_name or settings.ENV_REGION
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")

    def generate_response(self, prompt: str, system_prompt: str = None, **call_kwargs) -> str:
        """
        Generate a response from the configured model.

        Args:
            prompt (str): The user's input prompt.
            system_prompt (str, optional): System message for context.
            **call_kwargs: Override temperature / max_tokens for this call only.

        Returns:
            str: The model's response text.
        """
        system_prompt = system_prompt or "You are a helpful assistant."
        temperature = call_kwargs.get("temperature", self.temperature)
        max_tokens = call_kwargs.get("max_tokens", self.max_tokens)

        try:
            if _is_bedrock_model(self.model_name):
                result = invoke_bedrock_model(
                    model_name=self.model_name,
                    system_prompt=system_prompt,
                    input_prompt=prompt,
                    region_name=self.region_name,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
            else:
                # NOTE: keep the openai_model based native way as fallback.
                result = invoke_openai_model(
                    open_ai_model_name=self.model_name,
                    openai_api_key=self.api_key,
                    system_prompt=system_prompt,
                    input_prompt=prompt,
                )

            logger.debug("LLMClient response, model=%s, length=%d", self.model_name, len(result))
            return result

        except Exception as e:
            logger.error("LLMClient error, model=%s: %s", self.model_name, e)
            return f"Error generating response: {str(e)}"

    async def async_generate_response(self, prompt: str, system_prompt: str = None, **call_kwargs) -> str:
        """
        Async version of generate_response. Runs the blocking SDK calls in a
        thread-pool executor so the event loop is not blocked.

        Args:
            prompt (str): The user's input prompt.
            system_prompt (str, optional): System message for context.
            **call_kwargs: Override temperature / max_tokens for this call only.

        Returns:
            str: The model's response text.
        """
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            lambda: self.generate_response(prompt, system_prompt, **call_kwargs),
        )

    def set_model(self, new_model_name: str):
        """Switch to a different model at runtime."""
        self.model_name = new_model_name

    def update_config(self, **new_kwargs):
        """
        Update default parameters.
        Supported keys: temperature, max_tokens, region_name, api_key
        """
        for key in ("temperature", "max_tokens", "region_name", "api_key"):
            if key in new_kwargs:
                setattr(self, key, new_kwargs[key])
