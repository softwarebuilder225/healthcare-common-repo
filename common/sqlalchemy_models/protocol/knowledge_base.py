from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.protocol.agent import AIAgentSession


class KnowledgeBaseType(enum.Enum):
    INTERNAL            = "internal"
    EXTERNAL            = "external"
    CLINICAL_TRIALS_GOV = "clinical_trials_gov"
    RESEARCH_AGENT      = "research_agent"
    PROTOCOL_SPECIFIC   = "protocol_specific"



class KnowledgeBaseScope(enum.Enum):
    GLOBAL    = "global"
    PROTOCOL  = "protocol"



# Unified Knowledge Base Model
class KnowledgeBase(Base):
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
    
    # Relationships
    protocol = relationship("MyProtocol", back_populates="knowledge_base")
    agent_session = relationship("AIAgentSession")
    embeddings = relationship("KnowledgeBaseEmbeddings", back_populates="knowledge_base", cascade="all, delete-orphan")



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
    knowledge_base = relationship("KnowledgeBase", back_populates="embeddings")

    def as_dict(self):
        """Convert to dictionary, excluding vector embeddings for serialization"""
        result = {}
        for c in self.__table__.columns:
            if not c.name.startswith('embeddings_'):
                result[c.name] = getattr(self, c.name)
        return result