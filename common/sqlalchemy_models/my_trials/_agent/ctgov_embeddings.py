from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql import text
from pgvector.sqlalchemy import Vector

from common.sqlalchemy_models.base_class import Base


# =========================================================================================
# CLINICALTRIALS.GOV CONTENT & EMBEDDINGS (Public, shared across all protocols/orgs)
# =========================================================================================

class CtgovContent(Base):
    """
    Stores processed content from ClinicalTrials.gov studies.
    References the ctgov.studies table for the raw trial data.
    Content is deduplicated using content hash - same trial content stored only once.
    This table has NO deliverable_id or org_id - it's shared across all tenants.
    """
    __tablename__ = "ctgov_content"
    __table_args__ = (
        UniqueConstraint('nct_id', name='uq_ctgov_content_nct_id'),
        UniqueConstraint('source_content_hash', name='uq_ctgov_content_hash'),
        {'schema': 'my_trials'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Link to ctgov.studies table
    # TODO: Add FK to ctgov.studies.nct_id once ctgov schema is migrated to portal DB
    nct_id                  = Column(String(50), nullable=False, unique=True)
    
    # Content and deduplication
    source_content_hash     = Column(String(64), nullable=False, unique=True)  # SHA-256 hash of processed content
    content                 = Column(Text, nullable=False)  # All trial information combined and processed
    summary                 = Column(Text)  # AI-generated summary
    
    # Metadata
    title                   = Column(String(512))  # Brief title from CTGov
    trial_title             = Column(String(1024))  # Official/full trial title from CTGov
    additional_metadata     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))  # Phase, conditions, interventions, etc.
    
    # Audit columns
    created_at              = Column(DateTime(timezone=True), server_default=text('now()'), nullable=False)
    created_by              = Column(BigInteger)
    updated_at              = Column(DateTime(timezone=True), server_default=text('now()'), nullable=False)
    updated_by              = Column(BigInteger)
    
    # Relationships
    embeddings              = relationship("CtgovContentEmbedding", back_populates="ctgov_content", cascade="all, delete-orphan", passive_deletes=True)
    knowledge_base_entries  = relationship("KnowledgeBase", back_populates="ctgov_content", passive_deletes=True)


class CtgovContentEmbedding(Base):
    """
    Stores embeddings for ClinicalTrials.gov content.
    Can have multiple embeddings per trial (summary, full text, eligibility criteria, etc.)
    """
    __tablename__ = "ctgov_content_embeddings"
    __table_args__ = {'schema': 'my_trials'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    ctgov_content_id        = Column(BigInteger, ForeignKey('my_trials.ctgov_content.id', ondelete="CASCADE"), nullable=False)
    
    embedding_type          = Column(String(50), nullable=False, default='summary')  # 'summary', 'full_text', 'eligibility', 'interventions', etc.
    chunk_index             = Column(Integer)  # For chunked embeddings
    
    text_content            = Column(Text, nullable=False)  # The text that was embedded
    content_token_length    = Column(Integer)
    embedding               = Column(Vector(1536), nullable=False)  # text-embedding-3-large @ 1536 dimensions
    
    # Audit columns
    created_at              = Column(DateTime(timezone=True), server_default=text('now()'), nullable=False)
    created_by              = Column(BigInteger)
    updated_at              = Column(DateTime(timezone=True), server_default=text('now()'), nullable=False)
    updated_by              = Column(BigInteger)
    
    # Relationships
    ctgov_content           = relationship("CtgovContent", back_populates="embeddings", passive_deletes=True)
