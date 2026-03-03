"""
Knowledge Base Models - Core KB system for trial knowledge management

These models form the main knowledge base system for storing and organizing
trial-related content from multiple sources (data hub, CTGov, research agents).
Content is deduplicated and can be associated at different hierarchy levels.
"""

from sqlalchemy import Column, String, Integer, BigInteger, ForeignKey, Text, UniqueConstraint, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql import text
from pgvector.sqlalchemy import Vector

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.my_trials._main.enum import KnowledgeBaseType, KnowledgeBaseScope


# =========================================================================================
# MAIN KNOWLEDGE BASE TABLE (Deduplicated content storage)
# =========================================================================================

class KnowledgeBase(Base):
    """
    Main knowledge base table storing deduplicated content entries.
    Content can originate from Research Agent, CTGov, or Data Hub (tracked in sources).
    This table stores the actual content and metadata visible in the knowledge base UI.
    """
    __tablename__ = "knowledge_base"
    __table_args__ = (
        UniqueConstraint('content_hash', name='uq_kb_content_hash'),
        {'schema': 'my_trials'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Content and deduplication
    content_hash            = Column(String(64), nullable=False, unique=True)  # SHA-256 hash for deduplication
    content                 = Column(Text)  # Full text content
    summary                 = Column(Text)  # AI-generated or extracted summary
    
    # Display metadata
    title                   = Column(String(512), nullable=False)
    url                     = Column(Text)  # Source URL (for research agent) or S3 URL (for data hub)
    nct_id                  = Column(String(50))  # NCT ID if from CTGov
    file_name               = Column(String(512))  # Original filename if from data hub
    
    # Additional metadata
    additional_metadata     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationships
    embeddings              = relationship("KnowledgeBaseEmbedding", back_populates="knowledge_base", cascade="all, delete-orphan", passive_deletes=True)
    sources                 = relationship("KnowledgeBaseSource", back_populates="knowledge_base", cascade="all, delete-orphan", passive_deletes=True)
    associations            = relationship("KnowledgeBaseAssociations", back_populates="knowledge_base", cascade="all, delete-orphan", passive_deletes=True)


class KnowledgeBaseEmbedding(Base):
    """
    Stores embeddings for knowledge base entries.
    Can have multiple embeddings per entry (summary, full_text, chunks).
    """
    __tablename__ = "knowledge_base_embeddings"
    __table_args__ = {'schema': 'my_trials'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    knowledge_base_id       = Column(BigInteger, ForeignKey('my_trials.knowledge_base.id', ondelete="CASCADE"), nullable=False)
    
    embedding_type          = Column(String(50), nullable=False, default='summary')  # 'summary', 'full_text', 'chunk'
    chunk_index             = Column(Integer)  # For chunked embeddings
    
    text_content            = Column(Text, nullable=False)  # The text that was embedded
    content_token_length    = Column(Integer)
    embedding               = Column(Vector(1536), nullable=False)  # text-embedding-3-large @ 1536 dimensions
    
    # Relationships
    knowledge_base          = relationship("KnowledgeBase", back_populates="embeddings", passive_deletes=True)


# =========================================================================================
# KNOWLEDGE BASE SOURCE TRACKING
# =========================================================================================

class KnowledgeBaseSource(Base):
    """
    Tracks the origin source of a knowledge base entry.
    Links KB entry to its original source: Data Hub document, CTGov trial, or Research Agent result.
    One KB entry can have multiple sources if the same content was found from different origins.
    """
    __tablename__ = "knowledge_base_sources"
    __table_args__ = (
        # Prevent duplicate source tracking for same KB entry and source
        UniqueConstraint('knowledge_base_id', 'source_type', 'source_data_hub_id', 'source_ctgov_content_id', 'source_research_agent_id', name='uq_kb_source'),
        {'schema': 'my_trials'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    knowledge_base_id           = Column(BigInteger, ForeignKey('my_trials.knowledge_base.id', ondelete="CASCADE"), nullable=False)
    
    # Source tracking (where did this KB entry come from? Only one should be non-null)
    source_type                 = Column(Enum(KnowledgeBaseType, schema='my_trials', values_callable=lambda obj: [e.value for e in obj]), nullable=False)
    source_data_hub_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_data_hub.id', ondelete="CASCADE"))
    source_ctgov_content_id     = Column(BigInteger, ForeignKey('my_trials.ctgov_content.id', ondelete="CASCADE"))
    source_research_agent_id    = Column(BigInteger, ForeignKey('my_trials.kb_research_agent.id', ondelete="CASCADE"))
    
    # Relationships
    knowledge_base              = relationship("KnowledgeBase", back_populates="sources", passive_deletes=True)
    source_data_hub             = relationship("MyTrialDataHub", foreign_keys=[source_data_hub_id], passive_deletes=True)
    source_ctgov                = relationship("CtgovContent", foreign_keys=[source_ctgov_content_id], passive_deletes=True)
    source_research_agent       = relationship("KnowledgeBaseResearchAgent", foreign_keys=[source_research_agent_id], passive_deletes=True)


# =========================================================================================
# KNOWLEDGE BASE ASSOCIATIONS (Junction table for granular access control)
# =========================================================================================

class KnowledgeBaseAssociations(Base):
    """
    Junction table linking knowledge base entries to trial hierarchy (trial/module/deliverable/section).
    Provides granular access control - same KB entry can be associated with multiple locations.
    Supports trial-level, module-level, deliverable-level, and section-level associations.
    """
    __tablename__ = "knowledge_base_associations"
    __table_args__ = (
        # Prevent duplicate associations of same KB entry to same hierarchy location
        UniqueConstraint('knowledge_base_id', 'trial_id', 'module_id', 'deliverable_id', 'section_id', name='uq_kb_assoc_hierarchy'),
        {'schema': 'my_trials'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    knowledge_base_id           = Column(BigInteger, ForeignKey('my_trials.knowledge_base.id', ondelete="CASCADE"), nullable=False)
    
    # Hierarchy associations (trial required, others optional for granularity)
    trial_id                    = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id                   = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"))
    deliverable_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"))
    section_id                  = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"))
    
    # Association metadata
    scope                       = Column(Enum(KnowledgeBaseScope, schema='my_trials', values_callable=lambda obj: [e.value for e in obj]), nullable=False, default=KnowledgeBaseScope.PROTOCOL.value)
    tags                        = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    notes                       = Column(Text)  # User notes about this specific association
    
    # Relationships
    knowledge_base              = relationship("KnowledgeBase", back_populates="associations", passive_deletes=True)
    trial                       = relationship("MyTrial", back_populates="kb_associations", passive_deletes=True)
    module                      = relationship("MyTrialModule", back_populates="kb_associations", passive_deletes=True)
    deliverable                 = relationship("MyTrialDeliverable", back_populates="kb_associations", passive_deletes=True)
    section                     = relationship("MyTrialSection", back_populates="kb_associations", passive_deletes=True)
