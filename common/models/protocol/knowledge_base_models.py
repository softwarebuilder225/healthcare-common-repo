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
    title   : str
    url     : str
    date    : Optional[str] = None
    summary : Optional[str] = None

class PerplexitySearchResult(BaseModel):
    """Perplexity search result with additional fields"""
    results: List[PerplexitySearchResultItem] = []
    summary: str = Field(description="summary of the search results in markdown format")


class KnowledgeSearchResult(BaseModel):
    query: str
    source_type: str
    perplexity_results: Optional[List[PerplexitySearchResult]] = None
    message: str = Field(description="Main response content in markdown format")
    
    follow_up_questions: List[str] = Field(
        default_factory=list,
        description="""2-4 focused research questions the USER could ask the AGENT to explore related topics.
        These should be phrased as questions FROM the user TO the agent, suggesting valuable follow-up searches.
        Format examples:
        - 'Could you search for FDA guidance on [specific regulatory topic]?'
        - 'Can you find recent trials that used [specific approach]?'
        - 'What does the literature say about [related clinical question]?'
        
        Questions should:
        1. Be answerable with a Perplexity search
        2. Build on the current research context
        3. Explore related but distinct topics
        4. Balance specificity with practical scope (not too narrow, not too broad)"""
    )


class KnowledgeBaseDeps(BaseModel):
    pubmed_api_key: Optional[str] = None
    perplexity_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None
    protocol_id: int