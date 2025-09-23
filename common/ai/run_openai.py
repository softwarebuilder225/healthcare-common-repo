import logging
import openai
from botocore.exceptions import ClientError
from typing import Dict, Optional


logger = logging.getLogger(__name__)


def invoke_openai_model(open_ai_model_name: str, openai_api_key: str, system_prompt: str, input_prompt: str) -> Optional[Dict]:
    if openai_api_key is None:
        return Exception("OpenAI API key is not configured")

    if not open_ai_model_name:
        return Exception("OpenAI model name is not configured")
    
    if not system_prompt:
        return Exception("System prompt is required")
    
    if not input_prompt:
        return Exception("Input prompt is required")

    client = openai.OpenAI(api_key=openai_api_key)
    conversation = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": input_prompt},
    ]

    try:
        response = client.chat.completions.create(
            model=open_ai_model_name,
            messages=conversation,
            max_completion_tokens=128000,
        )

        generated_protocol_content = response.choices[0].message.content.strip()
        return generated_protocol_content

    except ClientError as e:
        logger.error(f"OpenAI client Error: {e}")
        return Exception("OpenAI client Error")
    except openai.APIConnectionError as e:
        logger.error(f"OpenAI API error: {e}")
        return Exception("OpenAI API error")
    except Exception as e:
        logger.error(f"Error during model invocation: {e}")
        return Exception("Error during model invocation")
