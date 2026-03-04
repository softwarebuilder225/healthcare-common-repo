from openai import OpenAI
from typing import List, Dict   
import concurrent.futures
import os
from common.llm.prompts import RESEARCH_SUMMARY_SYSTEM_PROMPT


# OpenAI Model Configuration Constants
class OpenAIConfig:
    """Configuration constants for OpenAI operations"""
    
    # Chat/Completion Models
    DEFAULT_CHAT_MODEL = 'gpt-4o'
    DEFAULT_MAX_TOKENS = 8000
    
    # Embedding Model Settings
    EMBEDDING_MODEL = 'text-embedding-3-large'
    EMBEDDING_DIMENSIONS = 1536  # Reduced from 3072 for PostgreSQL HNSW index compatibility
    
    # Summary Configuration
    TARGET_SUMMARY_LENGTH = '800-1200 tokens'  # Optimal for embedding quality
    
    # System Prompts
    SUMMARY_SYSTEM_PROMPT = RESEARCH_SUMMARY_SYSTEM_PROMPT

class OpenAIEmbedder:
    """
    This class uses OpenAI's API to generate embeddings for a list of input texts.
    Uses text-embedding-3-large model for optimal semantic search quality with complex queries.
    
    Default configuration:
    - Model: text-embedding-3-large
    - Dimensions: 1536 (reduced from 3072 for PostgreSQL HNSW index compatibility)
    """

    def __init__(self, model_name=None, dimensions=None):
        """
        Initialize the OpenAI embedder.
        
        Args:
            model_name: OpenAI embedding model to use (default: from OpenAIConfig.EMBEDDING_MODEL)
            dimensions: Embedding dimensions (default: from OpenAIConfig.EMBEDDING_DIMENSIONS)
                       Set to 1536 for PostgreSQL HNSW index compatibility (max supported: 2000)
        """
        self.model_name = model_name or OpenAIConfig.EMBEDDING_MODEL
        self.dimensions = dimensions or OpenAIConfig.EMBEDDING_DIMENSIONS
        self._client = None  # Lazy initialization

    @property
    def client(self):
        """Lazy initialization of OpenAI client"""
        if self._client is None:
            
            # Verify the API key is available
            if not os.environ.get('OPENAI_API_KEY'):
                raise ValueError("OPENAI_API_KEY not found in environment variables. Please check your SSM configuration.")
            
            self._client = OpenAI()
        return self._client

    def get_text_embeddings(self, texts: List[str]) -> Dict[str, Dict]:
        results = {}

        def fetch_embedding(text):
            # Call OpenAI API to get the embedding for the text
            response = self.client.embeddings.create(
                model=self.model_name,
                input=text,
                encoding_format="float",
                dimensions=self.dimensions
            )
            embedding = response.data[0].embedding
            token_length = response.usage.total_tokens
            return text, {"embedding": embedding, "token_length": token_length}

        # Using ThreadPoolExecutor to process API calls in parallel
        with concurrent.futures.ThreadPoolExecutor() as executor:
            # Map each text to a future
            future_to_text = {executor.submit(fetch_embedding, text): text for text in texts}
            for future in concurrent.futures.as_completed(future_to_text):
                text, result = future.result()
                results[text] = result

        return results

if __name__ == "__main__":
    embedder = OpenAIEmbedder()
    sample_texts = ["Hello, world!", "This is a test."]
    embeddings = embedder.get_text_embeddings(sample_texts)
    print(embeddings)
