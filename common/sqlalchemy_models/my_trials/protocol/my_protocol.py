from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.my_trials._general.sections import SectionList
from common.sqlalchemy_models.my_trials.protocol.knowledge_base    import KnowledgeBase

# -------------------------------------------------------------------------
# Enums
# -------------------------------------------------------------------------

class ProtocolStatus(enum.Enum):
    DRAFT       = "draft"
    IN_PROGRESS = "in_progress"
    IN_REVIEW   = "in_review"
    APPROVED    = "approved"
    FINALIZED   = "finalized"
    ARCHIVED    = "archived"



# -------------------------------------------------------------------------
# Main Models
# -------------------------------------------------------------------------

class MyProtocol(Base):
    __tablename__ = "my_protocols"
    __table_args__ = (
        UniqueConstraint('protocol_uq_id', name='uq_protocol_my_protocols'),
        {'schema': 'protocol'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_uq_id          = Column(String(16), nullable=False, unique=True)
    org_id                  = Column(BigInteger, nullable=False)
    trial_id                = Column(String(255), nullable=False)
    protocol_version_name   = Column(String(100), nullable=False)
    status                  = Column(Enum(ProtocolStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'), nullable=False, default="draft")
    workflow_definition_id  = Column(BigInteger, ForeignKey('protocol.workflow_definitions.id'), nullable=True)

    tags                    = Column(ARRAY(String), server_default='{}')
    notes                   = Column(Text)

    # Relationships
    trial_info              = relationship("ProtocolTrialInfo", back_populates="protocol", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    sections                = relationship("SectionList", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    section_infos           = relationship("SectionInfo", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    documents               = relationship("ProtocolDocument", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    team_members            = relationship("ProtocolTeamMember", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    conversations           = relationship("Conversation", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    shared_conversations    = relationship("SharedConversation", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    section_agent_settings  = relationship("SectionAgentSettings", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    generated_documents     = relationship("GeneratedDocument", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    knowledge_bases         = relationship("KnowledgeBase", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    kb_research_agent_results = relationship("KnowledgeBaseResearchAgentResults", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    usage_statistics        = relationship("MyProtocolUsageStatistics", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)
    workflow_definition     = relationship("WorkflowDefinition", passive_deletes=True)
    workflow_stage_instances = relationship("WorkflowStageInstance", back_populates="protocol", cascade="all, delete-orphan", passive_deletes=True)

    @classmethod
    def generate_protocol_id(cls):
        """Generate a unique protocol ID"""
        return f"KP-{uuid.uuid4().hex[:8].upper()}"


class ProtocolTrialInfo(Base):
    __tablename__ = "protocol_trial_info"
    __table_args__ = (
        UniqueConstraint('protocol_id', name='uq_protocol_trial_info'),
        {'schema': 'protocol'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id             = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False, unique=True)
    
    # Trial information
    trial_title             = Column(String(512))
    conditions              = Column(ARRAY(String))
    trial_info              = Column(Text)
    
    # Relationships
    protocol = relationship("MyProtocol", back_populates="trial_info", passive_deletes=True)



class ProtocolDocument(Base):
    __tablename__ = "protocol_documents"
    __table_args__ = (
        UniqueConstraint('protocol_id', 'file_name', name='uq_protocol_document'),
        {'schema': 'protocol'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    document_type = Column(String(20), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)  # S3 path or similar
    file_size = Column(BigInteger)
    mime_type = Column(String(100))
    
    # Metadata
    description = Column(Text)
    
    # Processing status
    is_processed = Column(Boolean, default=False)
    processed_at = Column(DateTime(timezone=True))
    extracted_content = Column(Text)  # Extracted text for search/AI
    additional_metadata = Column(JSONB)  # Additional metadata from processing
    
    # Relationships
    protocol = relationship("MyProtocol", back_populates="documents", passive_deletes=True)



class ProtocolTeamMember(Base):
    __tablename__ = "protocol_team_members"
    __table_args__ = (
        UniqueConstraint('protocol_id', 'user_id', name='uq_protocol_team_member'),
        {'schema': 'protocol'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id         = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    user_id             = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    role                = Column(String(100), nullable=False)
    # Permissions
    can_edit            = Column(Boolean, nullable=False, default=False)
    can_manage_team     = Column(Boolean, nullable=False, default=False)

    # Relationships
    protocol = relationship("MyProtocol", back_populates="team_members", passive_deletes=True)
    user = relationship("User", back_populates="protocol_team_members", passive_deletes=True)


# =========================================================================================
# USAGE STATISTICS AND ANALYTICS
# =========================================================================================

class MyProtocolUsageStatistics(Base):
    """
    Tracks usage statistics for protocols including research queries, token usage, and execution times.
    Used for billing, analytics, and fair usage monitoring.
    """
    __tablename__ = "my_protocol_usage_statistics"
    __table_args__ = {'schema': 'protocol'}

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Tracking identifiers
    user_id                 = Column(BigInteger, nullable=False)
    org_id                  = Column(BigInteger, nullable=False)
    protocol_id             = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    
    # Query/Operation details
    operation_type          = Column(String(100), nullable=False)  # 'research_query', 'embedding_generation', 'summary_generation', etc.
    source_type             = Column(String(100), nullable=False)  # 'research_agent', 'ctgov', 'private', 'chat', etc.
    query_text              = Column(Text)  # The actual query or operation description
    results_count           = Column(Integer)  # Number of results returned
    
    # Token usage tracking
    input_tokens            = Column(Integer)  # Tokens sent to LLM
    output_tokens           = Column(Integer)  # Tokens received from LLM
    total_tokens            = Column(Integer)  # Total tokens used
    
    # Performance metrics
    execution_time_ms       = Column(Integer)  # Time taken for the operation
    
    # Additional metadata
    additional_metadata     = Column(JSONB, server_default='{}')  # Model used, API version, etc.
    
    # Relationships
    protocol                = relationship("MyProtocol", back_populates="usage_statistics", passive_deletes=True)
