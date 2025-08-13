from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects    import postgresql
from sqlalchemy.dialects.postgresql import ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
from uuid import uuid4

from common.sqlalchemy_models.protocol.enum import KnowledgeSourceType

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.protocol.enum import KnowledgeSourceType, KnowledgeBaseType, KnowledgeBaseScope


class KnowledgeBase(Base):
    __tablename__ = "knowledge_base"
    __table_args__ = (
        UniqueConstraint('source_id', 'source_type', 'scope', 'protocol_id', name='uq_kb_source_scope'),
        {'schema': 'protocol'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Scope - determines if this is global or protocol-specific
    scope               = Column(Enum(KnowledgeBaseScope, schema='protocol',values_callable=lambda obj: [e.value for e in obj]), nullable=False, default=KnowledgeBaseScope.PROTOCOL.value)
    protocol_id         = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"))  # NULL for global scope
    
    # Knowledge base metadata
    type                = Column(Enum(KnowledgeBaseType, schema='protocol',values_callable=lambda obj: [e.value for e in obj]), nullable=False)
    source_id           = Column(String(255), nullable=False)  # Document ID, CT.gov ID, etc.
    source_type         = Column(String(100), nullable=False)  # document, clinical_trial, etc.
    title               = Column(String(512))

    s3_url              = Column(Text)
    source_url          = Column(Text)

    is_active           = Column(Boolean, default=True)  # Indicates if this KB is currently active
    research_context    = Column(postgresql.JSONB, server_default='{}')  # What the agent was researching

    tags                = Column(ARRAY(String), nullable=False, server_default='{}')
    notes               = Column(Text)

    # Relationships
    protocol            = relationship("MyProtocol", back_populates="knowledge_bases", passive_deletes=True)
    embeddings          = relationship("KnowledgeBaseEmbeddings", back_populates="knowledge_base", cascade="all, delete-orphan", passive_deletes=True)


# Research and Tool Usage Tracking
class ResearchQuery(Base):
    __tablename__ = "knowledge_base_research_queries"
    __table_args__ = {'schema': 'protocol'}

    id                = Column(BigInteger, primary_key=True, autoincrement=True)
    query_text        = Column(Text, nullable=False)
    source_type       = Column(String(100), nullable=False)  # Changed from Enum to String(100)
    results_count     = Column(Integer)
    execution_time_ms = Column(Integer)
    research_metadata = Column(postgresql.JSONB, server_default='{}')



class KnowledgeBaseAgentResults(Base):
    __tablename__ = "knowledge_base_agent_results"
    __table_args__ = (
        UniqueConstraint("protocol_id", "url","conversation_id", name='uq_kb_agent_results'),
        {'schema': 'protocol'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id         = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    conversation_id     = Column(BigInteger, nullable=True)  # Using UUID for conversation ID
    title               = Column(String(512), nullable=False)
    url                 = Column(Text)
    date                = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    summary             = Column(Text, nullable=True)
    in_kb               = Column(Boolean, default=False, nullable=False) #Indicates if this result is already in the knowledge base
    summary_id          = Column(BigInteger, ForeignKey('protocol.knowledge_base_agent_summaries.id', ondelete="CASCADE"), nullable=False)

    # Relationships
    protocol            = relationship("MyProtocol", back_populates="kb_agent_results", passive_deletes=True)
    agent_summary       = relationship("KnowledgeBaseAgentSummaries", back_populates="agent_results", passive_deletes=True)

class KnowledgeBaseAgentSummaries(Base):
    __tablename__ = "knowledge_base_agent_summaries"
    __table_args__ = (
        UniqueConstraint("protocol_id", "summary", name='uq_kb_agent_summaries'),
        {'schema': 'protocol'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id         = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    summary             = Column(Text, nullable=False)
    agent_output        = Column(postgresql.JSONB, server_default='{}')

    # Relationships
    protocol            = relationship("MyProtocol", back_populates="kb_agent_summaries", passive_deletes=True)
    agent_results       = relationship("KnowledgeBaseAgentResults", back_populates="agent_summary", cascade="all, delete-orphan", passive_deletes=True)


class KnowledgeBaseContent(Base):
    __tablename__ = "knowledge_base_content"
    __table_args__ = ({'schema': 'protocol'})

    id                     = Column(BigInteger, primary_key=True, autoincrement=True)
    knowledge_base_id      = Column(BigInteger, ForeignKey('protocol.knowledge_base.id', ondelete="CASCADE"), nullable=False)

    content                = Column(Text)
    summary                = Column(Text)  # AI-generated summary of all research
    structured_data        = Column(postgresql.JSONB, server_default='{}')  # For structured information
    embedding_id           = Column(BigInteger, ForeignKey('protocol.knowledge_base_embeddings.id', ondelete="SET NULL"), nullable=True)

    # Relationships
    # knowledge_base      = relationship("KnowledgeBase", back_populates="embeddings", passive_deletes=True)
    embedding              = relationship("KnowledgeBaseEmbeddings", back_populates="content", passive_deletes=True)



class KnowledgeBaseEmbeddings(Base):
    __tablename__ = "knowledge_base_embeddings"
    __table_args__ = {'schema': 'protocol'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    knowledge_base_id       = Column(BigInteger, ForeignKey('protocol.knowledge_base.id', ondelete="CASCADE"), nullable=False)
    content_token_length    = Column(Integer)
    embeddings              = Column(Vector(1024))
    
    # Relationships
    knowledge_base          = relationship("KnowledgeBase", back_populates="embeddings", passive_deletes=True)
    # agent_results         = relationship("KnowledgeBaseAgentResults", back_populates="embedding", foreign_keys="KnowledgeBaseAgentResults.embedding_id")
    content                 = relationship("KnowledgeBaseContent", back_populates="embedding", passive_deletes=True)
