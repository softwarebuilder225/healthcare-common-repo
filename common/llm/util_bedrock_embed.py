"""
AWS Bedrock Embedder - Uses Amazon Nova Multimodal Embeddings

This module provides embedding generation using AWS Bedrock's Nova model:
- Model: amazon.nova-2-multimodal-embeddings-v1:0
- Dimensions: 1024 (supports 256, 384, 1024, 3072)
- Indexing purpose: GENERIC_INDEX | Retrieval purpose: TEXT_RETRIEVAL
- Context: 8K tokens max (~30,000 characters)
- Features: Unified semantic space for text, images, documents, video, audio
"""

import boto3
import json
import logging
from typing import List, Dict, Union
import concurrent.futures
from botocore.exceptions import ClientError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)


class BedrockEmbedderConfig:
    """Configuration constants for AWS Bedrock embeddings"""
    
    # Model Settings
    MODEL_ID = "amazon.nova-2-multimodal-embeddings-v1:0"
    IMAGE_DESCRIBE_MODEL_ID = "amazon.nova-lite-v1:0"  # Used for figure/image description in PDF/DOCX processing
    SCHEMA_VERSION = "nova-multimodal-embed-v1"
    EMBEDDING_DIMENSIONS = 1024  # Supported: 256, 384, 1024, 3072

    # embeddingPurpose valid values:
    #   Indexing (storing content):  GENERIC_INDEX
    #   Retrieval (search queries):  TEXT_RETRIEVAL, IMAGE_RETRIEVAL, VIDEO_RETRIEVAL,
    #                                DOCUMENT_RETRIEVAL, AUDIO_RETRIEVAL, GENERIC_RETRIEVAL
    #   Other:                       CLASSIFICATION, CLUSTERING
    INDEX_PURPOSE = "GENERIC_INDEX"    # Use when indexing/storing content in vector DB
    QUERY_PURPOSE = "TEXT_RETRIEVAL"   # Use when querying against a text-only index

    TRUNCATION_MODE = "END"  # Truncate from the end if text exceeds token limit
    
    # Token Limits (AWS Bedrock Nova Multimodal Embeddings)
    MAX_INPUT_TOKENS = 8192  # Maximum tokens per request (8K context)
    MAX_TEXT_LENGTH_CHARS = 30000  # Safe character limit (~7500 tokens for English text)
    
    # Batch Processing
    MAX_WORKERS = 5


class BedrockEmbedder:
    """
    AWS Bedrock embedder using Amazon Nova Multimodal Embeddings.
    
    Features:
    - Supports 4 dimension sizes: 256, 384, 1024, 3072
    - Use GENERIC_INDEX for indexing, TEXT_RETRIEVAL for search queries
    - Automatic truncation handling (8K token limit)
    - Parallel processing for batch operations
    - Compatible with PostgreSQL pgvector
    - Unified semantic space for multimodal content
    
    Default configuration:
    - Model: amazon.nova-2-multimodal-embeddings-v1:0
    - Dimensions: 1024
    - Purpose: GENERIC_INDEX (for indexing; use TEXT_RETRIEVAL for queries)
    - Truncation: END
    """

    def __init__(
        self,
        model_id: str = None,
        dimensions: int = None,
        embedding_purpose: str = None,
        truncation_mode: str = None,
        region_name: str = 'us-east-1'
    ):
        """
        Initialize the Bedrock embedder.
        
        Args:
            model_id: Bedrock model ID (default: amazon.nova-2-multimodal-embeddings-v1:0)
            dimensions: Embedding dimensions - 256, 384, 1024, or 3072 (default: 1024)
            embedding_purpose: GENERIC_INDEX (indexing), TEXT_RETRIEVAL (search queries),
                               GENERIC_RETRIEVAL, CLASSIFICATION, CLUSTERING (default: GENERIC_INDEX)
            truncation_mode: START, END, or NONE (default: END)
            region_name: AWS region (default: us-east-1)
        """
        self.model_id = model_id or BedrockEmbedderConfig.MODEL_ID
        self.dimensions = dimensions or BedrockEmbedderConfig.EMBEDDING_DIMENSIONS
        self.embedding_purpose = embedding_purpose or BedrockEmbedderConfig.INDEX_PURPOSE
        self.truncation_mode = truncation_mode or BedrockEmbedderConfig.TRUNCATION_MODE
        self.region_name = region_name
        self._client = None  # Lazy initialization

    @property
    def client(self):
        """Lazy initialization of Bedrock client"""
        if self._client is None:
            try:
                self._client = boto3.client(
                    service_name='bedrock-runtime',
                    region_name=self.region_name
                )
                logger.info(f"Initialized Bedrock client for region: {self.region_name}")
            except Exception as e:
                logger.error(f"Failed to initialize Bedrock client: {e}")
                raise
        return self._client

    @retry(
        retry=retry_if_exception_type(ClientError),
        wait=wait_exponential(min=1, max=30),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def _invoke_model(self, text: str) -> Dict:
        """
        Invoke Bedrock model to get embedding for a single text.
        
        Args:
            text: Input text to embed
            
        Returns:
            Dict with 'embedding' and 'token_length'
        """
        try:
            # Prepare request body for Nova Multimodal Embeddings API
            request_body = {
                "schemaVersion": BedrockEmbedderConfig.SCHEMA_VERSION,
                "taskType": "SINGLE_EMBEDDING",
                "singleEmbeddingParams": {
                    "embeddingPurpose": self.embedding_purpose,
                    "embeddingDimension": self.dimensions,
                    "text": {
                        "truncationMode": self.truncation_mode,
                        "value": text
                    }
                }
            }
            
            # Invoke the model
            response = self.client.invoke_model(
                modelId=self.model_id,
                contentType="application/json",
                accept="application/json",
                body=json.dumps(request_body),
            )
            
            # Parse response - embeddings is an array; use first element
            response_body = json.loads(response['body'].read())
            embeddings_list = response_body.get('embeddings', [])
            
            if not embeddings_list:
                raise ValueError("No embeddings returned from Bedrock")
            
            first = embeddings_list[0]
            embedding = first.get('embedding')
            truncated_char_length = first.get('truncatedCharLength')  # Set only if text was truncated
            
            if not embedding:
                raise ValueError("Empty embedding vector returned from Bedrock")
            
            if truncated_char_length:
                logger.warning(f"Text was truncated at char {truncated_char_length} (input length: {len(text)})")
            
            # Bedrock does not return token counts; approximate via 4 chars/token heuristic.
            # truncatedCharLength is only set when the input was truncated by the model.
            char_count = truncated_char_length or len(text)
            return {
                "embedding": embedding,
                "token_length": char_count // 4
            }
            
        except Exception as e:
            logger.error(f"Error invoking Bedrock model: {e}")
            raise

    def get_text_embeddings(self, texts: List[str]) -> Dict[str, Dict]:
        """
        Generate embeddings for multiple texts using parallel processing.
        
        Args:
            texts: List of input texts to embed
            
        Returns:
            Dict mapping each text to its embedding and token length:
            {
                "text1": {"embedding": [...], "token_length": 150},
                "text2": {"embedding": [...], "token_length": 200}
            }
        """
        results = {}

        def fetch_embedding(text):
            """Helper function to fetch embedding for a single text"""
            try:
                result = self._invoke_model(text)
                return text, result
            except Exception as e:
                logger.error(f"Failed to get embedding for text (length: {len(text)}): {e}")
                # Return None for failed embeddings
                return text, None

        # Using ThreadPoolExecutor to process API calls in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=BedrockEmbedderConfig.MAX_WORKERS) as executor:
            # Map each text to a future
            future_to_text = {executor.submit(fetch_embedding, text): text for text in texts}
            
            for future in concurrent.futures.as_completed(future_to_text):
                text, result = future.result()
                if result is not None:
                    results[text] = result
                else:
                    logger.warning(f"Skipping text due to embedding failure (length: {len(text)})")

        return results

    def get_text_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for a single text (convenience method).
        
        Args:
            text: Input text to embed
            
        Returns:
            Embedding vector as list of floats
        """
        result = self._invoke_model(text)
        return result["embedding"]

    @retry(
        retry=retry_if_exception_type(ClientError),
        wait=wait_exponential(min=1, max=30),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def _invoke_model_image(self, image_bytes: bytes, image_format: str = "png") -> Dict:
        """
        Invoke Bedrock model to get embedding for a single image.
        
        Args:
            image_bytes: Raw image bytes
            image_format: Image format string (png, jpeg, gif, webp)
            
        Returns:
            Dict with 'embedding' and 'token_length'
        """
        import base64
        try:
            request_body = {
                "schemaVersion": BedrockEmbedderConfig.SCHEMA_VERSION,
                "taskType": "SINGLE_EMBEDDING",
                "singleEmbeddingParams": {
                    "embeddingPurpose": self.embedding_purpose,
                    "embeddingDimension": self.dimensions,
                    "image": {
                        "format": image_format,
                        "source": {
                            "bytes": base64.b64encode(image_bytes).decode("utf-8")
                        }
                    }
                }
            }

            response = self.client.invoke_model(
                modelId=self.model_id,
                contentType="application/json",
                accept="application/json",
                body=json.dumps(request_body),
            )

            response_body = json.loads(response['body'].read())
            embeddings_list = response_body.get('embeddings', [])

            if not embeddings_list:
                raise ValueError("No embeddings returned from Bedrock for image")

            first = embeddings_list[0]
            embedding = first.get('embedding')

            if not embedding:
                raise ValueError("Empty embedding vector returned from Bedrock for image")

            return {"embedding": embedding, "token_length": len(image_bytes)}

        except Exception as e:
            logger.error(f"Error invoking Bedrock model for image: {e}")
            raise

    def get_image_embedding(self, image_bytes: bytes, image_format: str = "png") -> List[float]:
        """
        Generate embedding for a single image.

        Args:
            image_bytes: Raw image bytes
            image_format: Image format (png, jpeg, gif, webp). Defaults to png.

        Returns:
            Embedding vector as list of floats
        """
        # Normalise format alias: jpg → jpeg
        fmt = "jpeg" if image_format.lower() in ("jpg", "jpeg") else image_format.lower()
        result = self._invoke_model_image(image_bytes, fmt)
        return result["embedding"]


# Convenience function for backward compatibility
def get_bedrock_embeddings(texts: Union[str, List[str]], **kwargs) -> Union[List[float], Dict[str, Dict]]:
    """
    Convenience function to get embeddings using Bedrock.
    
    Args:
        texts: Single text string or list of texts
        **kwargs: Additional arguments passed to BedrockEmbedder
        
    Returns:
        If single text: embedding vector
        If list: dict mapping texts to embeddings
    """
    embedder = BedrockEmbedder(**kwargs)
    
    if isinstance(texts, str):
        return embedder.get_text_embedding(texts)
    else:
        return embedder.get_text_embeddings(texts)


if __name__ == "__main__":
    # Test the embedder
    embedder = BedrockEmbedder()
    
    # Test single embedding
    print("Testing single text embedding...")
    text = "This is a test sentence for clinical trial protocols."
    embedding = embedder.get_text_embedding(text)
    print(f"Embedding dimension: {len(embedding)}")
    print(f"Sample values: {embedding[:5]}")
    
    # Test batch embeddings
    print("\nTesting batch embeddings...")
    texts = [
        "Phase 3 clinical trial for oncology treatment",
        "Eligibility criteria: adults aged 18-65",
        "Primary endpoint: overall survival at 12 months"
    ]
    embeddings = embedder.get_text_embeddings(texts)
    print(f"Generated {len(embeddings)} embeddings")
    for text, data in embeddings.items():
        print(f"  - {text[:50]}... -> {len(data['embedding'])} dims, ~{data['token_length']} tokens")
