from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from datetime import datetime, timezone




class KnowledgeBaseSummary(BaseModel):
    molecule_name: str
    indication: str
    total_items: int
    summary: str
    key_insights: List[str] = []
    research_gaps: List[str] = []
    recommendations: List[str] = []

 
# Knowledge Base Models
class KnowledgeItemSummary(BaseModel):
    title: str
    source_type: str
    url: Optional[str] = None
    summary: str
    key_findings: List[str] = []
    relevance_score: int = Field(ge=1, le=10)
    created_at: datetime


 

class PerplexitySearchResultItem(BaseModel):
    title: str
    url: str
    date: str

class PerplexitySearchResult(BaseModel):
    """Perplexity search result with additional fields"""
    results: List[PerplexitySearchResultItem] = []
    summary: str


class KnowledgeSearchResult(BaseModel):
    query: str
    source_type: str
    perplexity_results: Optional[List[PerplexitySearchResult]] = None
    summary: str


class KnowledgeBaseDeps(BaseModel):
    pubmed_api_key: Optional[str] = None
    perplexity_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    user_id: int
    protocol_id: int