import os
import torch
from transformers import AutoModel, AutoTokenizer
from typing import Dict, List, Any, Tuple, Union, Optional


def load_embedding_model(model_name: str) -> Tuple[AutoModel, AutoTokenizer]:
    """Load HF model and tokenizer"""
    os.environ['TOKENIZERS_PARALLELISM'] = 'False'
    device: str = 'cuda' if torch.cuda.is_available() else ('mps' if torch.backends.mps.is_available() else 'cpu')
    model = AutoModel.from_pretrained(model_name, trust_remote_code=True)
    # padding_side='left' is required for decoder-based embedding models (e.g. Qwen3-Embedding)
    # so that the last token position always holds the real last token, not a pad token.
    tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True, padding_side='left')
    model.to(device)
    return model, tokenizer
