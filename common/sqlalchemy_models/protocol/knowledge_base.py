from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid
from uuid import uuid4

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.protocol.enum import KnowledgeSourceType, KnowledgeBaseType, KnowledgeBaseScope



# Unified Knowledge Base Model
class KnowledgeBaseOrig(Base):
    __tablename__ = "knowledge_base"
    __table_args__ = (
        UniqueConstraint('source_id', 'source_type', 'scope', 'protocol_id', name='uq_kb_source_scope'),
        {'schema': 'protocol'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Scope - determines if this is global or protocol-specific
    scope = Column(Enum(KnowledgeBaseScope, schema='protocol'), nullable=False, default=KnowledgeBaseScope.GLOBAL)
    protocol_id = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"))  # NULL for global scope
    
    # Knowledge base metadata
    kb_type = Column(Enum(KnowledgeBaseType, schema='protocol'), nullable=False)
    source_id = Column(String(255), nullable=False)  # Document ID, CT.gov ID, etc.
    source_type = Column(String(100), nullable=False)  # document, clinical_trial, etc.
    
    # Content
    title = Column(String(512))
    content = Column(Text)
    structured_data = Column(JSONB)  # For structured information
    
    # Search and categorization
    tags = Column(ARRAY(String))
    conditions = Column(ARRAY(String))
    
    # Research agent specific fields
    agent_session_id = Column(BigInteger, ForeignKey('protocol.ai_agent_sessions.id'))
    research_context = Column(JSONB)  # What the agent was researching
    summary = Column(Text)  # AI-generated summary of all research

    # Relationships
    # protocol = relationship("MyProtocol", back_populates="knowledge_base")
    # agent_session = relationship("AIAgentSession")
    # embeddings = relationship("KnowledgeBaseEmbeddings", back_populates="knowledge_base", cascade="all, delete-orphan")


class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    protocol_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("protocols.id"), nullable=False)
    molecule_name = Column(String(200), nullable=False)
    indication = Column(String(500), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    research_status = Column(String(50), default="pending")  # pending, in_progress, completed
    summary = Column(Text)  # AI-generated summary of all research
    
    # Relationships
    # protocol = relationship("Protocol", back_populates="knowledge_base")
    # research_items = relationship("KnowledgeItem", back_populates="knowledge_base")

class KnowledgeBaseEmbeddings(Base):
    __tablename__ = 'knowledge_base_embeddings'
    __table_args__ = (
        UniqueConstraint('knowledge_base_id', 'embedding_model_name', name='uq_kb_embeddings_model'),
        {'schema': 'protocol'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    knowledge_base_id = Column(BigInteger, ForeignKey('protocol.knowledge_base.id', ondelete="CASCADE"), nullable=False)
    
    # Embedding metadata
    embedding_model_name = Column(String(255), nullable=False)
    embedding_model_version = Column(String(100))
    embedding_dimensions = Column(Integer, nullable=False)
    
    # Content metadata
    content_token_length = Column(Integer)
    content_hash = Column(String(255))  # Hash of the content that was embedded
    
    # Embeddings - support different sizes
    embeddings_512 = Column(Vector(512))
    embeddings_768 = Column(Vector(768))
    embeddings_1024 = Column(Vector(1024))
    embeddings_1536 = Column(Vector(1536))

    # Relationships
    # knowledge_base = relationship("KnowledgeBase", back_populates="embeddings")

    def as_dict(self):
        """Convert to dictionary, excluding vector embeddings for serialization"""
        result = {}
        for c in self.__table__.columns:
            if not c.name.startswith('embeddings_'):
                result[c.name] = getattr(self, c.name)
        return result
   



class KnowledgeItem(Base):
    __tablename__ = "knowledge_items"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    knowledge_base_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("knowledge_bases.id"), nullable=False)
    source_type = Column(Enum(KnowledgeSourceType), nullable=False)
    title = Column(String(1000))
    url = Column(Text)
    content = Column(Text)
    summary = Column(Text)  # AI-generated summary
    key_findings = Column(JSONB)  # Structured key points
    relevance_score = Column(Integer)  # 1-10 relevance to the protocol
    citations = Column(JSONB)  # Citation information
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    research_metadata = Column(JSONB)  # Source-specific metadata
    
    # Relationships
    # knowledge_base = relationship("KnowledgeBase", back_populates="research_items")



# Research and Tool Usage Tracking
class ResearchQuery(Base):
    __tablename__ = "research_queries"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    knowledge_base_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("knowledge_bases.id"))
    agent_run_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("agent_runs.id"))
    query_text = Column(Text, nullable=False)
    source_type = Column(Enum(KnowledgeSourceType), nullable=False)
    results_count = Column(Integer)
    execution_time_ms = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    research_metadata = Column(JSONB)


class KnowledgeBaseAgentResults(Base):
    __tablename__ = "knowledge_base_agent_results"
    __table_args__ = (
        UniqueConstraint("protocol_id", "url", "summary_id", name='uq_kb_agent_results'),
        {'schema': 'protocol'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id = Column(BigInteger, nullable=False)
    title = Column(String(512), nullable=False)
    url = Column(Text)
    date = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    content = Column(Text,nullable=True)  # Full content if available
    summary = Column(Text,nullable=True)
    summary_id = Column(BigInteger, ForeignKey('protocol.knowledge_base_agent_summaries.id', ondelete="CASCADE"), nullable=False)

    
    # Relationships
    # knowledge_base = relationship("KnowledgeBase", back_populates="agent_results")
class KnowledgeBaseAgentSummaries(Base):
    __tablename__ = "knowledge_base_agent_summaries"
    __table_args__ = (
        UniqueConstraint("protocol_id", "summary", name='uq_kb_agent_summaries'),
        {'schema': 'protocol'}
    )
    

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id = Column(BigInteger, nullable=False)
    summary = Column(Text, nullable=False)
    agent_output = Column(JSONB,nullable =False)


class KnowledgeBaseContext(Base):
    __tablename__ = "knowledge_base_context"
    __table_args__ = (
        UniqueConstraint('protocol_id', 'content_hash', name='uq_kb_context'),
        {'schema': 'protocol'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id = Column(BigInteger, nullable=False)
    content = Column(Text, nullable=False)
    content_hash = Column(String(255), nullable=False)  
