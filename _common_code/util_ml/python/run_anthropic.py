from botocore.exceptions import ClientError
from typing import Dict, Optional
import anthropic

from util_postgres import publish_error_message

MODEL_ID                = "anthropic.claude-3-sonnet-20240229-v1:0"
ANTHROPIC_MODEL_NAME    = "claude-3-5-sonnet-20240620"

def invoke_model(anthropic_api_key: str, 
                 prompt: str) -> Optional[Dict]:

    if anthropic_api_key is None:
        return publish_error_message("Anthropic API key is not set")

    client = anthropic.Anthropic(api_key=anthropic_api_key)
    conversation = [
        {
            "role": "user",
            "content": [{
                "type": "text",
                "text": prompt}],
        }
    ]
    
    try:
        response = client.messages.create(
            model       = ANTHROPIC_MODEL_NAME,
            messages    = conversation,
            max_tokens  = 8192,
            temperature = 0
        )

        generated_criteria_detail = response.content[0].text.strip()
        return generated_criteria_detail

    except ClientError as e:
        print(f"Anthropic client Error: {e}")
        return None    
    except anthropic.APIError as e:
        print(f"Anthropic API error: {e}")
        return None    
    except Exception as e:
        print(f"Error during model invocation: {e}")
        return None
