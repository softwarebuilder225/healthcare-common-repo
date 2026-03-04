"""
Knowledge Base - Research Agent Models

These models are specific to the research agent functionality (Perplexity-based search).
Core knowledge base models are in _main/knowledge_base.py.
"""

from sqlalchemy import Column, String, Boolean, BigInteger, ForeignKey, Text, Integer, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql import text
from pgvector.sqlalchemy import Vector

from common.sqlalchemy_models.base_class import Base


# =========================================================================================
# PUBLIC CONTENT STORAGE - RESEARCH AGENT (Shared across all protocols/orgs)
# =========================================================================================

class KnowledgeBaseResearchAgent(Base):
    """
    Stores content from Research Agent (Perplexity search results).
    Content is deduplicated using content hash to avoid redundant storage and embeddings.
    This table has NO deliverable_id or org_id - it's shared across all tenants.
    """
    __tablename__ = "kb_research_agent"
    __table_args__ = (
        UniqueConstraint('source_content_hash', name='uq_kb_research_agent_hash'),
        {'schema': 'my_trials'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Source identification
    source_id_hash          = Column(String(255), nullable=False)  # Hash of URL
    source_url              = Column(Text, nullable=False)  # Original URL
    
    # Content and deduplication
    source_content_hash     = Column(String(64), nullable=False, unique=True)  # SHA-256 hash of content
    content                 = Column(Text)  # Scraped/extracted content from the URL
    summary                 = Column(Text)  # AI-generated summary
    s3_key                  = Column(Text)  # S3 key of the original fetched file (raw bytes)
    
    # Metadata
    title                   = Column(String(512))
    additional_metadata     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))  # Additional metadata (author, date, etc.)
    
    # Relationships
    embeddings              = relationship("KnowledgeBaseResearchAgentEmbedding", back_populates="research_content", cascade="all, delete-orphan", passive_deletes=True)
    agent_results           = relationship("KnowledgeBaseResearchAgentResults", back_populates="research_content")


class KnowledgeBaseResearchAgentEmbedding(Base):
    """
    Stores embeddings for Research Agent content.
    Can have multiple embeddings per content (full text, summary, chunks).
    """
    __tablename__ = "kb_research_agent_embeddings"
    __table_args__ = {'schema': 'my_trials'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    kb_research_agent_id    = Column(BigInteger, ForeignKey('my_trials.kb_research_agent.id', ondelete="CASCADE"), nullable=False)
    
    embedding_type          = Column(String(50), nullable=False, default='summary')  # 'summary', 'full_text', 'chunk'
    chunk_index             = Column(Integer)  # For chunked embeddings
    
    text_content            = Column(Text, nullable=False)  # The text that was embedded
    content_token_length    = Column(Integer)
    embedding               = Column(Vector(1024), nullable=False)  # AWS Bedrock Nova Multimodal @ 1024 dimensions
    
    # Relationships
    research_content        = relationship("KnowledgeBaseResearchAgent", back_populates="embeddings", passive_deletes=True)


# =========================================================================================
# RESEARCH AGENT TRACKING
# =========================================================================================

class KnowledgeBaseResearchAgentResults(Base):
    """
    Tracks research agent search results per conversation.
    Users can select which results to add to their protocol's knowledge base.
    Links to conversation (which provides deliverable_id and section_id context).
    """
    __tablename__ = "kb_research_agent_results"
    __table_args__ = (
        UniqueConstraint("conversation_id", "url", name='uq_kb_research_agent_results'),
        {'schema': 'my_trials'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id             = Column(BigInteger, ForeignKey('my_trials.conversations.id', ondelete="CASCADE"), nullable=False)
    
    # Search result details
    title                       = Column(String(512), nullable=False)
    url                         = Column(Text, nullable=False)
    snippet                     = Column(Text)  # Preview/snippet from search
    date                        = Column(String(50))  # Publication date from Perplexity (format varies)
    
    # Status
    in_kb                       = Column(Boolean, default=False, nullable=False)  # Has this been added to KB?
    kb_research_agent_id        = Column(BigInteger, ForeignKey('my_trials.kb_research_agent.id', ondelete="SET NULL"))  # Link to content if added
    knowledge_base_id           = Column(BigInteger, ForeignKey('my_trials.knowledge_base.id', ondelete="SET NULL"))  # Link to KB entry if added
    
    # Metadata
    search_query                = Column(Text)  # What query generated this result

    # Relationships
    conversation                = relationship("Conversation", back_populates="kb_research_agent_results", passive_deletes=True)
    research_content            = relationship("KnowledgeBaseResearchAgent", back_populates="agent_results")
    knowledge_base              = relationship("KnowledgeBase", passive_deletes=True)
