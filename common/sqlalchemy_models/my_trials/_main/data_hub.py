from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql import text
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
from uuid import uuid4


from common.sqlalchemy_models.base_class import Base


# =========================================================================================
# ORGANIZATION-SPECIFIC CONTENT (Private documents)
# =========================================================================================

class MyTrialDataHub(Base):
    """
    Stores content for trial-specific documents (uploaded PDFs, Word docs, etc.).
    Content is deduplicated using content hash.
    """
    __tablename__ = "my_trial_data_hub"
    __table_args__ = (
        UniqueConstraint('trial_id', 'source_content_hash', name='uq_my_trial_data_hub_content_hash'),
        {'schema': 'my_trials'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete='CASCADE'), nullable=False)  # Trial ID associated with this content

    # Source identification
    source_id_hash          = Column(String(255), nullable=False)  # Document ID hash, filename hash, etc.
    
    # S3 Storage
    s3_url                  = Column(Text, nullable=False)  # S3 URL for the document
    
    # Content and deduplication
    source_content_hash     = Column(String(64), nullable=False)  # SHA-256 hash of content
    content                 = Column(Text)  # Extracted text from document
    summary                 = Column(Text)  # AI-generated summary
    
    # Metadata
    title                   = Column(String(512))
    file_name               = Column(String(512))
    file_type               = Column(String(50))  # 'pdf', 'docx', etc.
    file_size_bytes         = Column(BigInteger)
    category                = Column(String(255))  # Category for organization (e.g., 'Regulatory Guidelines', 'Reference Protocols', 'Templates')
    source                  = Column(String(255))  # Source of the document (e.g., 'FDA', 'EMA', 'Internal', 'Vendor')
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))  # Tags for categorization and filtering
    notes                   = Column(Text)  # Additional notes or comments
    additional_metadata     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationships
    trial                   = relationship("MyTrial", back_populates="data_hub_documents", passive_deletes=True)
    embeddings              = relationship("MyTrialDataHubEmbedding", back_populates="data_hub_content", cascade="all, delete-orphan", passive_deletes=True)
    associations            = relationship("MyTrialDataHubAssociations", back_populates="data_hub", cascade="all, delete-orphan", passive_deletes=True)
    knowledge_base_entries  = relationship("KnowledgeBase", back_populates="my_trials_data_hub_content", passive_deletes=True)

class MyTrialDataHubEmbedding(Base):
    """
    Embeddings for organization-specific private content.
    """
    __tablename__ = "my_trial_data_hub_embeddings"
    __table_args__ = {'schema': 'my_trials'}
    
    id                              = Column(BigInteger, primary_key=True, autoincrement=True)
    data_hub_id                     = Column(BigInteger, ForeignKey('my_trials.my_trial_data_hub.id', ondelete="CASCADE"), nullable=False)
    
    embedding_type                  = Column(String(50), nullable=False, default='summary')  # 'summary', 'full_text', 'chunk'
    chunk_index                     = Column(Integer)  # For chunked embeddings of large documents
    
    text_content                    = Column(Text, nullable=False)  # The text that was embedded
    content_token_length            = Column(Integer)
    embedding                       = Column(Vector(1536), nullable=False)  # text-embedding-3-large @ 1536 dimensions
    
    # Relationships
    data_hub_content                = relationship("MyTrialDataHub", back_populates="embeddings", passive_deletes=True)


class MyTrialDataHubAssociations(Base):
    """
    Junction table linking a MyTrialDataHub document to a trial, module, and/or deliverable.
    Supports trial-level (trial_id set, others null), module-level (trial_id + module_id set,
    deliverable_id null), and deliverable-level (all set) associations.
    """
    __tablename__ = "my_trial_data_hub_associations"
    __table_args__ = (
        UniqueConstraint('data_hub_id', 'trial_id', 'module_id', 'deliverable_id', name='uq_data_hub_association'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    data_hub_id             = Column(BigInteger, ForeignKey('my_trials.my_trial_data_hub.id', ondelete="CASCADE"), nullable=False)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=True)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=True)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=True)

    # Relationships
    data_hub                = relationship("MyTrialDataHub", back_populates="associations", passive_deletes=True)
    trial                   = relationship("MyTrial", passive_deletes=True)
    module                  = relationship("MyTrialModule", back_populates="data_hub_associations", passive_deletes=True)
    deliverable             = relationship("MyTrialDeliverable", back_populates="data_hub_associations", passive_deletes=True)
