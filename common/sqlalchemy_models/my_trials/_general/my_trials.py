from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid

from common.sqlalchemy_models.base_class import Base
from .enum import DeliverableType, MyTrialsStatus


# -------------------------------------------------------------------------
# Main Models
# -------------------------------------------------------------------------

class MyTrials(Base):
    __tablename__ = "my_trials"
    __table_args__ = (
        UniqueConstraint('my_trials_uq_id', name='uq_my_trials_my_trials'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_uq_id          = Column(String(16), nullable=False, unique=True)
    org_id                  = Column(BigInteger, nullable=False)
    trial_id                = Column(String(255), nullable=False)
    my_trials_version_name   = Column(String(100), nullable=False)
    status                  = Column(Enum(MyTrialsStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, default="draft")

    tags                    = Column(ARRAY(String), server_default='{}')
    notes                   = Column(Text)

    # Relationships
    trial_info              = relationship("MyTrialsInfo", back_populates="my_trials", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    documents               = relationship("MyTrialsDocuments", back_populates="my_trials", cascade="all, delete-orphan", passive_deletes=True)
    team_members            = relationship("MyTrialsTeamMember", back_populates="my_trials", cascade="all, delete-orphan", passive_deletes=True)
    deliverables            = relationship("MyTrialsDeliverables", back_populates="my_trials", cascade="all, delete-orphan", passive_deletes=True)
    
    @classmethod
    def generate_my_trials_id(cls):
        """Generate a unique my trials ID"""
        return f"MT-{uuid.uuid4().hex[:8].upper()}"


class MyTrialsInfo(Base):
    __tablename__ = "my_trials_trial_info"
    __table_args__ = (
        UniqueConstraint('my_trials_id', name='uq_my_trials_trial_info'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_id             = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False, unique=True)

    # Trial information
    trial_title             = Column(String(512))
    conditions              = Column(ARRAY(String))
    
    # Relationships
    my_trials = relationship("MyTrials", back_populates="trial_info", passive_deletes=True)



class MyTrialsDocuments(Base):
    __tablename__ = "my_trials_documents"
    __table_args__ = (
        UniqueConstraint('my_trials_id', 'file_name', name='uq_my_trials_document'),
        {'schema': 'my_trials'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_id = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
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
    my_trials = relationship("MyTrials", back_populates="documents", passive_deletes=True)



class MyTrialsTeamMember(Base):
    __tablename__ = "my_trials_team_members"
    __table_args__ = (
        UniqueConstraint('my_trials_id', 'user_id', name='uq_my_trials_team_member'),
        {'schema': 'my_trials'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_id         = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    user_id             = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    role                = Column(String(100), nullable=False)
    # Permissions
    can_edit            = Column(Boolean, nullable=False, default=False)
    can_manage_team     = Column(Boolean, nullable=False, default=False)

    # Relationships
    my_trials = relationship("MyTrials", back_populates="team_members", passive_deletes=True)
    user = relationship("User", back_populates="my_trials_team_members", passive_deletes=True)



class RefDeliverables(Base):
    __tablename__ = "ref_deliverables"
    __table_args__ = (
        UniqueConstraint('deliverable_uq_id', name='uq_ref_deliverables_deliverable_uq_id'),
        {'schema': 'my_trials'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_uq_id   = Column(Enum(DeliverableType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, unique=True)
    name                = Column(String(255), nullable=False)
    description         = Column(Text)
    stage               = Column(String(100))
    category            = Column(String(100))
    display_order       = Column(Integer, nullable=True)
    notes               = Column(Text)
    tags                = Column(ARRAY(String), server_default='{}')



class MyTrialsDeliverables(Base):
    __tablename__ = "my_trials_deliverables"
    __table_args__ = (
        UniqueConstraint('my_trials_id', 'deliverable_uq_id', name='uq_my_trials_deliverables'),
        {'schema': 'my_trials'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_id        = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    org_id              = Column(BigInteger, nullable=False)
    deliverable_uq_id   = Column(Enum(DeliverableType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False)
    workflow_definition_id = Column(BigInteger, ForeignKey('my_trials.workflow_definitions.id'), nullable=True)
    status              = Column(Enum(MyTrialsStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, default="draft")
    name                = Column(String(255), nullable=False)
    description         = Column(Text)
    stage               = Column(String(100))
    category            = Column(String(100))
    display_order       = Column(Integer, nullable=True)
    notes               = Column(Text)
    tags                = Column(ARRAY(String), server_default='{}')

    # Relationships
    my_trials = relationship("MyTrials", back_populates="deliverables", passive_deletes=True)
    workflow_definition = relationship("WorkflowDefinition", passive_deletes=True)
    trial_contexts = relationship("MyTrialsDeliverablesTrialContext", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    sections = relationship("SectionList", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    conversations = relationship("Conversation", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    shared_conversations = relationship("SharedConversation", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    section_agent_settings = relationship("SectionAgentSettings", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    section_infos = relationship("SectionInfo", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    knowledge_bases = relationship("KnowledgeBase", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    private_data_sources = relationship("KnowledgeBasePrivateDataSources", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    document_templates = relationship("DocumentTemplate", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    generated_documents = relationship("GeneratedDocument", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    workflow_stage_instances = relationship("WorkflowStageInstance", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    kb_research_agent_results = relationship("KnowledgeBaseResearchAgentResults", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)



class MyTrialsDeliverablesTrialContext(Base):
    __tablename__ = "my_trials_deliverables_trial_context"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id      = Column(BigInteger, ForeignKey('my_trials.my_trials_deliverables.id', ondelete="CASCADE"), nullable=False)
    
    # Context fields
    context_type        = Column(String(100))  # e.g., "trial_background", "regulatory", "market_data"
    trial_info          = Column(Text, nullable=False)
    source              = Column(String(255))  # Optional: where this context came from
    
    # Metadata
    notes               = Column(Text)
    tags                = Column(ARRAY(String), server_default='{}')
    
    # Relationships
    deliverable = relationship("MyTrialsDeliverables", back_populates="trial_contexts", passive_deletes=True)
