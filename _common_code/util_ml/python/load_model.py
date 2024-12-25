import os
import torch
from transformers import AutoModel, AutoTokenizer
from typing import Dict, List, Any, Tuple, Union, Optional


def load_embedding_model(model_name: str) -> Tuple[AutoModel, AutoTokenizer]:
    """Load HF model and tokenizer"""
    os.environ['TOKENIZERS_PARALLELISM'] = 'False'
    device: str = 'cuda' if torch.cuda.is_available() else ('mps' if torch.backends.mps.is_available() else 'cpu')
    model = AutoModel.from_pretrained(model_name,trust_remote_code=True)
    tokenizer = AutoTokenizer.from_pretrained(model_name,trust_remote_code=True)
    model.to(device)
    return model, tokenizer


def embed(text: str, model: AutoModel, tokenizer: AutoTokenizer, max_length: int = 8192) -> torch.Tensor:

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model.to(device)

    tokens = tokenizer(text, return_tensors="pt", padding=True, truncation=True, max_length=max_length, add_special_tokens=True).to(device)

    with torch.no_grad():
        output = model(**tokens)
        
    # Assuming the model returns a tuple with hidden states as the first element
    if isinstance(output, tuple):
        hidden_states = output[0]
    else:
        hidden_states = output.last_hidden_state
    
    embedding = hidden_states.mean(dim=1) # Mean pooling
    embedding = torch.nn.functional.normalize(embedding, p=2, dim=1)  # Normalize
    embedding = embedding.squeeze().cpu().numpy().tolist()
    num_tokens = len(tokens[0])

    return embedding, num_tokens