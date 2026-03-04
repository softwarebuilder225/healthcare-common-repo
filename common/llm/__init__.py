"""
LLM utilities for embeddings and AI model interactions.

This package provides:
- OpenAI embeddings (text-embedding-3-large, 1536 dimensions) [legacy]
- AWS Bedrock embeddings (Nova Multimodal, 1024 dimensions)
"""

from .util_openai_embed import *
from .util_bedrock_embed import *
from .prompts import *

__all__ = []
