import os
from litellm import completion, logging
from enum import Enum
from logging import getLogger

logging = getLogger(__name__)


class ModelProvider(Enum):
    BEDROCK_CLAUDE_SONNET_4_5 = "bedrock/us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    BEDROCK_CLAUDE_SONNET_4_6 = "bedrock/us.anthropic.claude-sonnet-4-6"
    OPENAI_5_mini = "gpt-5-mini"

class LiteLLMClient:
    """
    A general-purpose class to interact with various language models using LiteLLM.
    Allows flexible model selection and configuration.
    """

    def __init__(self, model_name: str, variable_name: str = None, api_key: str = None, **kwargs):
        """
        Initialize the LiteLLM client with a model and optional configuration.
        
        Args:
            variable_name (str, optional): Environment variable name to store the API key
            model_name (str): Name of the model (e.g., 'gpt-3.5-turbo', 'claude-3-opus', etc.)
            api_key (str, optional): API key for the model provider
            **kwargs: Additional parameters for model configuration
        """
        self.model_name = model_name
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")  # Fallback to env variable
        self.kwargs = kwargs  # Store additional parameters like temperature, max_tokens, etc.

        # Set API key in environment if provided
        if self.api_key:
            if variable_name:
                os.environ[variable_name] = self.api_key
            else:
                os.environ["ANTHROPIC_API_KEY"] = self.api_key
        
    def generate_response(self, prompt: str, system_prompt: str = None, **call_kwargs) -> str:
        """
        Generate a response from the model based on a prompt.
        
        Args:
            prompt (str): The user's input prompt
            system_prompt (str, optional): System message for context
            **call_kwargs: Additional call-specific parameters (overrides init kwargs)
        
        Returns:
            str: The model's response
        """
        try:
            # Prepare the messages
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            # Merge kwargs: call-specific kwargs override initialization kwargs
            combined_kwargs = {**self.kwargs, **call_kwargs}

            # Make the API call using LiteLLM
            response = completion(
                model=self.model_name,
                messages=messages,
                **combined_kwargs
            )

            # Extract and return the response             
            logging.debug("this is the response: %s", response.choices[0].message.content.strip())
            return response.choices[0].message.content.strip()


        except Exception as e:
            return f"Error generating response: {str(e)}"

    def set_model(self, new_model_name: str):
        """
        Change the model being used by the client.
        
        Args:
            new_model_name (str): The new model name to use
        """
        self.model_name = new_model_name

    def update_config(self, **new_kwargs):
        """
        Update the configuration parameters for the model.
        
        Args:
            **new_kwargs: New configuration parameters to update
        """
        self.kwargs.update(new_kwargs)


# Example usage
# if __name__ == "__main__":
#     # Initialize the client with a model (e.g., OpenAI's GPT-3.5-turbo)
#     client = LiteLLMClient(
#         model_name="gpt-3.5-turbo",
#         api_key="your-api-key-here",
#         temperature=0.7,
#         max_tokens=150
#     )

#     # Generate a response
#     prompt = "Write a short poem about the moon."
#     system_prompt = "You are a creative poet."
#     response = client.generate_response(prompt, system_prompt)
#     print("Response:", response)

#     # Generate batch responses
#     prompts = [
#         "Write a short poem about the moon.",
#         "Explain quantum computing in simple terms.",
#         "What are the benefits of regular exercise?"
#     ]
#     responses = client.generate_batch_responses(prompts, system_prompt)
#     for i, response in enumerate(responses):
#         print(f"Response {i+1}:", response)

#     # Switch model (e.g., to Anthropic's Claude)
#     client.set_model("claude-3-opus")
#     response = client.generate_response(prompt, system_prompt, temperature=0.9)
#     print("Claude Response:", response)

#     # Update configuration
#     client.update_config(max_tokens=200)
#     response = client.generate_response(prompt)
#     print("Updated Response:", response)