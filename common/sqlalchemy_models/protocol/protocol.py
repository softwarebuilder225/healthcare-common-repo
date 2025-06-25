from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid

from common.sqlalchemy_models.base_class import Base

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



class ContentVersionStatus(enum.Enum):
    DRAFT               = "draft"
    AI_GENERATED        = "ai_generated"
    SUBMITTED           = "submitted"
    IN_REVIEW           = "in_review"
    APPROVED            = "approved"
    REJECTED            = "rejected"
    SUPERSEDED          = "superseded"

class ApprovalAction(enum.Enum):
    SUBMIT_FOR_REVIEW   = "submit_for_review"
    APPROVE             = "approve"
    REJECT              = "reject"
    REQUEST_REVISION    = "request_revision"
    WITHDRAW            = "withdraw"
    REASSIGN            = "reassign"

class WorkflowAction(enum.Enum):
    SUBMIT_FOR_REVIEW = "submit_for_review"
    APPROVE           = "approve"
    REQUEST_REVISION  = "request_revision"
    REJECT            = "reject"
    LOCK              = "lock"
    UNLOCK            = "unlock"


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
    status                  = Column(Enum(ProtocolStatus, schema='protocol'), nullable=False, default=ProtocolStatus.DRAFT)
    tags                    = Column(ARRAY(String), server_default='{}')
    notes                   = Column(Text)

    # Relationships
    trial_info          = relationship("ProtocolTrialInfo", back_populates="protocol", uselist=False, cascade="all, delete-orphan")
    sections            = relationship("ProtocolSection", back_populates="protocol", cascade="all, delete-orphan")
    documents           = relationship("ProtocolDocument", back_populates="protocol", cascade="all, delete-orphan")
    knowledge_base      = relationship("KnowledgeBase", back_populates="protocol", cascade="all, delete-orphan")
    team_members        = relationship("ProtocolTeamMember", back_populates="protocol", cascade="all, delete-orphan")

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
    background_scientific   = Column(Text)
    trial_rationale         = Column(Text)
    target_demographic      = Column(JSONB)  # Age range, gender, etc.
    
    # Additional trial metadata
    primary_indication      = Column(String(255))
    study_phase             = Column(String(50))  # Phase I, II, III, IV
    study_type              = Column(String(100))  # Interventional, Observational
    intervention_model      = Column(String(100))  # Parallel, Crossover, Single Group
    primary_purpose         = Column(String(255))  # Treatment, Prevention, Diagnostic
    
    # Relationships
    protocol = relationship("MyProtocol", back_populates="trial_info")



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
    metadata = Column(JSONB)  # Additional metadata from processing
    
    # Relationships
    protocol = relationship("MyProtocol", back_populates="documents")



class ProtocolTeamMember(Base):
    __tablename__ = "protocol_team_members"
    __table_args__ = (
        UniqueConstraint('protocol_id', 'user_id', name='uq_protocol_team_member'),
        {'schema': 'protocol'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    user_id = Column(BigInteger, nullable=False)
    role = Column(String(100), nullable=False)  # owner, editor, reviewer, viewer
    
    # Permissions
    can_edit = Column(Boolean, default=False)
    can_review = Column(Boolean, default=False)
    can_approve = Column(Boolean, default=False)
    can_manage_team = Column(Boolean, default=False)
    
    
    # Relationships
    protocol = relationship("MyProtocol", back_populates="team_members")