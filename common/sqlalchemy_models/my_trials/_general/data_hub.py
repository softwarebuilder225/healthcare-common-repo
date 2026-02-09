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

class MyTrialsDataHub(Base):
    """
    Stores content for organization-specific private documents (uploaded PDFs, Word docs, etc.).
    These are NOT shared across organizations. Each org has its own content.
    Content is deduplicated within the organization using content hash.
    """
    __tablename__ = "my_trials_data_hub"
    __table_args__ = (
        UniqueConstraint('org_id', 'source_content_hash', name='uq_my_trials_data_hub_content_hash'),
        {'schema': 'my_trials'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)  # Organization that owns this content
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
    organization            = relationship("Organization", back_populates="data_hub_documents", passive_deletes=True)
    trial                   = relationship("MyTrials", back_populates="data_hub_documents", passive_deletes=True)
    embeddings              = relationship("MyTrialsDataHubEmbedding", back_populates="data_hub_content", cascade="all, delete-orphan", passive_deletes=True)
    deliverable_associations = relationship("MyTrialsDataHubDeliverables", back_populates="data_hub", cascade="all, delete-orphan", passive_deletes=True)
    knowledge_base_entries  = relationship("KnowledgeBase", back_populates="my_trials_data_hub_content", passive_deletes=True)

class MyTrialsDataHubEmbedding(Base):
    """
    Embeddings for organization-specific private content.
    """
    __tablename__ = "my_trials_data_hub_embeddings"
    __table_args__ = {'schema': 'my_trials'}
    
    id                              = Column(BigInteger, primary_key=True, autoincrement=True)
    data_hub_id                     = Column(BigInteger, ForeignKey('my_trials.my_trials_data_hub.id', ondelete="CASCADE"), nullable=False)
    
    embedding_type                  = Column(String(50), nullable=False, default='summary')  # 'summary', 'full_text', 'chunk'
    chunk_index                     = Column(Integer)  # For chunked embeddings of large documents
    
    text_content                    = Column(Text, nullable=False)  # The text that was embedded
    content_token_length            = Column(Integer)
    embedding                       = Column(Vector(1536), nullable=False)  # text-embedding-3-large @ 1536 dimensions
    
    # Relationships
    data_hub_content                = relationship("MyTrialsDataHub", back_populates="embeddings", passive_deletes=True)


class MyTrialsDataHubDeliverables(Base):
    """
    Junction table for many-to-many relationship between MyTrialsDataHub and MyTrialsDeliverables.
    Allows one data hub artifact to be associated with multiple deliverables.
    """
    __tablename__ = "my_trials_data_hub_deliverables"
    __table_args__ = (
        UniqueConstraint('data_hub_id', 'deliverable_id', name='uq_data_hub_deliverable'),
        {'schema': 'my_trials'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    data_hub_id             = Column(BigInteger, ForeignKey('my_trials.my_trials_data_hub.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trials_deliverables.id', ondelete="CASCADE"), nullable=False)
        
    # Relationships
    data_hub                = relationship("MyTrialsDataHub", back_populates="deliverable_associations", passive_deletes=True)
    deliverable             = relationship("MyTrialsDeliverables", back_populates="data_hub_associations", passive_deletes=True)
