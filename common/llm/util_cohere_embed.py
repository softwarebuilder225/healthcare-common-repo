import base64
import boto3
import json
import logging
from typing import List, Dict, Union
import concurrent.futures
from botocore.exceptions import ClientError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)


class CohereEmbedderConfig:
    MODEL_ID = "cohere.embed-v4:0"
    EMBEDDING_DIMENSIONS = 1536
    MAX_BATCH_SIZE = 96
    MAX_WORKERS = 5
    INDEX_INPUT_TYPE = "search_document"
    QUERY_INPUT_TYPE = "search_query"


class CohereEmbedder:
    """
    AWS Bedrock embedder using Cohere Embed v4.

    Cohere Embed v4 is asymmetric: index with search_document, query with search_query.
    Unlike Nova, Cohere supports true batch calls — up to 96 texts per invoke_model call.
    """

    def __init__(
        self,
        model_id: str = None,
        dimensions: int = None,
        input_type: str = None,
        region_name: str = 'us-east-1'
    ):
        self.model_id = model_id or CohereEmbedderConfig.MODEL_ID
        self.dimensions = dimensions or CohereEmbedderConfig.EMBEDDING_DIMENSIONS
        self.input_type = input_type or CohereEmbedderConfig.INDEX_INPUT_TYPE
        self.region_name = region_name
        self._client = None

    @property
    def client(self):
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
    def _invoke_batch(self, texts: List[str], input_type: str) -> List[List[float]]:
        request_body = {
            "texts": texts,
            "input_type": input_type,
            "embedding_types": ["float"],
            "output_dimension": self.dimensions,
            "truncate": "END",
        }

        response = self.client.invoke_model(
            modelId=self.model_id,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(request_body),
        )

        response_body = json.loads(response['body'].read())
        embeddings_payload = response_body.get('embeddings', [])
        if isinstance(embeddings_payload, dict):
            embeddings = embeddings_payload.get('float', [])
        else:
            embeddings = embeddings_payload

        if not embeddings:
            raise ValueError(f"No embeddings returned from Cohere for batch of {len(texts)} texts")

        if len(embeddings) != len(texts):
            raise ValueError(
                f"Cohere returned {len(embeddings)} embeddings for {len(texts)} input texts"
            )

        return embeddings

    def get_text_embeddings(self, texts: List[str]) -> Dict[str, Dict]:
        """
        Generate embeddings for multiple texts using parallel batch calls.

        Returns:
            {text: {"embedding": [...], "token_length": int}}
        """
        results = {}

        batch_size = CohereEmbedderConfig.MAX_BATCH_SIZE
        batches = [texts[i:i + batch_size] for i in range(0, len(texts), batch_size)]

        def fetch_batch(batch: List[str]):
            try:
                vectors = self._invoke_batch(batch, self.input_type)
                return [(text, {"embedding": vec, "token_length": len(text) // 4})
                        for text, vec in zip(batch, vectors)]
            except Exception as e:
                logger.error(f"Failed to get embeddings for batch of {len(batch)} texts: {e}")
                return [(text, None) for text in batch]

        with concurrent.futures.ThreadPoolExecutor(max_workers=CohereEmbedderConfig.MAX_WORKERS) as executor:
            future_to_batch = {executor.submit(fetch_batch, batch): batch for batch in batches}

            for future in concurrent.futures.as_completed(future_to_batch):
                for text, result in future.result():
                    if result is not None:
                        results[text] = result
                    else:
                        logger.warning(f"Skipping text due to embedding failure (length: {len(text)})")

        return results

    def get_text_embedding(self, text: str) -> List[float]:
        vectors = self._invoke_batch([text], self.input_type)
        return vectors[0]

    @retry(
        retry=retry_if_exception_type(ClientError),
        wait=wait_exponential(min=1, max=30),
        stop=stop_after_attempt(3),
        reraise=True,
    )
    def get_image_embedding(self, image_bytes: bytes, image_format: str = 'png') -> List[float]:
        # Cohere Embed v4 accepts base64-encoded images via the `images` field.
        # Bedrock expects a data URI rather than raw base64.
        b64 = base64.b64encode(image_bytes).decode('utf-8')
        request_body = {
            "images": [f"data:image/{image_format};base64,{b64}"],
            "input_type": self.input_type,
            "embedding_types": ["float"],
            "output_dimension": self.dimensions,
        }
        response = self.client.invoke_model(
            modelId=self.model_id,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(request_body),
        )
        response_body = json.loads(response['body'].read())
        embeddings_payload = response_body.get('embeddings', [])
        if isinstance(embeddings_payload, dict):
            embeddings = embeddings_payload.get('float', [])
        else:
            embeddings = embeddings_payload
        if not embeddings:
            raise ValueError("No image embedding returned from Cohere")
        return embeddings[0]

    def get_query_embedding(self, query: str) -> List[float]:
        # Forces QUERY_INPUT_TYPE regardless of instance default — Cohere retrieval quality
        # degrades if query and document use the same input_type.
        vectors = self._invoke_batch([query], CohereEmbedderConfig.QUERY_INPUT_TYPE)
        return vectors[0]


def get_cohere_embeddings(texts: Union[str, List[str]], **kwargs) -> Union[List[float], Dict[str, Dict]]:
    embedder = CohereEmbedder(**kwargs)

    if isinstance(texts, str):
        return embedder.get_text_embedding(texts)
    else:
        return embedder.get_text_embeddings(texts)


if __name__ == "__main__":
    embedder = CohereEmbedder()

    print("Testing single text embedding...")
    text = "This is a test sentence for clinical trial protocols."
    embedding = embedder.get_text_embedding(text)
    print(f"Embedding dimension: {len(embedding)}")
    print(f"Sample values: {embedding[:5]}")

    print("\nTesting query embedding...")
    query = "What are the eligibility criteria for oncology trials?"
    query_embedding = embedder.get_query_embedding(query)
    print(f"Query embedding dimension: {len(query_embedding)}")
    print(f"Sample values: {query_embedding[:5]}")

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
