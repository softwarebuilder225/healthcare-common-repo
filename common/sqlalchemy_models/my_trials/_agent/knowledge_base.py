from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql import text
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
from uuid import uuid4


from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.my_trials._agent.enum import KnowledgeBaseType, KnowledgeBaseScope
from common.sqlalchemy_models.my_trials._agent.ctgov_embeddings import CtgovContent, CtgovContentEmbedding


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
    
    # Metadata
    title                   = Column(String(512))
    additional_metadata     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))  # Additional metadata (author, date, etc.)
    
    # Relationships
    embeddings              = relationship("KnowledgeBaseResearchAgentEmbedding", back_populates="research_content", cascade="all, delete-orphan", passive_deletes=True)
    knowledge_base_entries  = relationship("KnowledgeBase", back_populates="research_agent_content", passive_deletes=True)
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
    embedding               = Column(Vector(1536), nullable=False)  # text-embedding-3-large @ 1536 dimensions
    
    # Relationships
    research_content        = relationship("KnowledgeBaseResearchAgent", back_populates="embeddings", passive_deletes=True)


# =========================================================================================
# PROTOCOL KNOWLEDGE BASE (References to content)
# =========================================================================================

class KnowledgeBase(Base):
    """
    Protocol-level knowledge base entries. This is what users see when accessing their protocol's KB.
    This table contains references to the actual content stored in type-specific tables above.
    Multiple protocols can reference the same public content without duplicating storage/embeddings.
    """
    __tablename__ = "knowledge_base"
    __table_args__ = (
        # A protocol can reference the same content only once
        UniqueConstraint('deliverable_id', 'kb_research_agent_id', name='uq_kb_protocol_research_agent'),
        UniqueConstraint('deliverable_id', 'ctgov_content_id', name='uq_kb_protocol_ctgov'),
        {'schema': 'my_trials'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    
    # Knowledge base type and scope
    type                        = Column(Enum(KnowledgeBaseType, schema='my_trials', values_callable=lambda obj: [e.value for e in obj]), nullable=False)
    scope                       = Column(Enum(KnowledgeBaseScope, schema='my_trials', values_callable=lambda obj: [e.value for e in obj]), nullable=False, default=KnowledgeBaseScope.PROTOCOL.value)
    
    # Foreign keys to actual content (only one should be non-null based on type)
    kb_research_agent_id        = Column(BigInteger, ForeignKey('my_trials.kb_research_agent.id', ondelete="CASCADE"))
    ctgov_content_id            = Column(BigInteger, ForeignKey('my_trials.ctgov_content.id', ondelete="CASCADE"))
    my_trials_data_hub_id       = Column(BigInteger, ForeignKey('my_trials.my_trial_data_hub.id', ondelete="CASCADE")) 
    
    # Protocol-specific metadata
    is_active                   = Column(Boolean, default=True, nullable=False)
    tags                        = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    notes                       = Column(Text)  # User notes about this KB entry
    
    # Relationships
    deliverable                 = relationship("MyTrialDeliverable", back_populates="knowledge_bases", passive_deletes=True)
    research_agent_content      = relationship("KnowledgeBaseResearchAgent", back_populates="knowledge_base_entries", passive_deletes=True)
    ctgov_content               = relationship("CtgovContent", back_populates="knowledge_base_entries", passive_deletes=True)
    my_trials_data_hub_content  = relationship("MyTrialDataHub", back_populates="knowledge_base_entries", passive_deletes=True)

# =========================================================================================
# RESEARCH AGENT TRACKING
# =========================================================================================

class KnowledgeBaseResearchAgentResults(Base):
    """
    Tracks research agent search results per conversation.
    Users can select which results to add to their protocol's knowledge base.
    """
    __tablename__ = "kb_research_agent_results"
    __table_args__ = (
        UniqueConstraint("deliverable_id", "conversation_id", "url", name='uq_kb_research_agent_results'),
        {'schema': 'my_trials'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    conversation_id             = Column(BigInteger, nullable=False)
    
    # Search result details
    title                       = Column(String(512), nullable=False)
    url                         = Column(Text, nullable=False)
    snippet                     = Column(Text)  # Preview/snippet from search
    date                        = Column(String(50))  # Publication date from Perplexity (format varies)
    
    # Status
    in_kb                       = Column(Boolean, default=False, nullable=False)  # Has this been added to KB?
    kb_research_agent_id        = Column(BigInteger, ForeignKey('my_trials.kb_research_agent.id', ondelete="SET NULL"))  # Link to content if added
    
    # Metadata
    search_query                = Column(Text)  # What query generated this result

    # Relationships
    deliverable                 = relationship("MyTrialDeliverable", back_populates="kb_research_agent_results", passive_deletes=True)
    research_content            = relationship("KnowledgeBaseResearchAgent", back_populates="agent_results")
