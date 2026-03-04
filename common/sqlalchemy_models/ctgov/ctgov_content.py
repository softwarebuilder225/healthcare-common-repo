"""
CTGov Content Models - ClinicalTrials.gov content storage and embeddings

These models store processed content from ClinicalTrials.gov studies.
Content is deduplicated and shared across all tenants (no org_id).
"""

from sqlalchemy import Column, String, Integer, BigInteger, ForeignKey, Text, UniqueConstraint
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
    
    # Link to ctgov.studies table (in db_m database)
    nct_id                  = Column(String(50), nullable=False, unique=True)
    
    # Content and deduplication
    source_content_hash     = Column(String(64), nullable=False, unique=True)  # SHA-256 hash of processed content
    content                 = Column(Text, nullable=False)  # All trial information combined and formatted
    summary                 = Column(Text)  # AI-generated summary (optional)
    
    # Metadata
    title                   = Column(String(512))  # Brief title from CTGov
    trial_title             = Column(String(1024))  # Official/full trial title from CTGov
    additional_metadata     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))  # Phase, conditions, interventions, etc.
    
    # Relationships
    embeddings              = relationship("CtgovContentEmbedding", back_populates="ctgov_content", cascade="all, delete-orphan", passive_deletes=True)


class CtgovContentEmbedding(Base):
    """
    Stores embeddings for ClinicalTrials.gov content.
    Uses AWS Bedrock Nova Multimodal Embeddings (1024 dimensions) for semantic search.
    """
    __tablename__ = "ctgov_content_embeddings"
    __table_args__ = {'schema': 'my_trials'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    ctgov_content_id        = Column(BigInteger, ForeignKey('my_trials.ctgov_content.id', ondelete="CASCADE"), nullable=False)
    
    embedding_type          = Column(String(50), nullable=False, default='full_text')  # 'full_text', 'summary', 'eligibility', etc.
    chunk_index             = Column(Integer)  # For chunked embeddings (if content too large)
    
    text_content            = Column(Text, nullable=False)  # The text that was embedded
    content_token_length    = Column(Integer)
    embedding               = Column(Vector(1024), nullable=False)  # AWS Bedrock Nova Multimodal @ 1024 dimensions
    
    # Relationships
    ctgov_content           = relationship("CtgovContent", back_populates="embeddings", passive_deletes=True)
