from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.protocol.agent import AIAgentSession


class SectionType(enum.Enum):
    SYNOPSIS                = "synopsis"
    BACKGROUND              = "background"
    OBJECTIVES              = "objectives"
    STUDY_DESIGN            = "study_design"
    STUDY_POPULATION        = "study_population"
    INTERVENTION            = "intervention"
    OUTCOME_MEASURES        = "outcome_measures"
    STATISTICAL_ANALYSIS    = "statistical_analysis"
    ETHICS                  = "ethics"
    DATA_MANAGEMENT         = "data_management"
    SAFETY                  = "safety"
    MONITORING              = "monitoring"
    REFERENCES              = "references"
    APPENDICES              = "appendices"
    CUSTOM                  = "custom"

class SectionStatus(enum.Enum):
    NOT_STARTED         = "not_started"
    DRAFT               = "draft"
    AI_GENERATED        = "ai_generated"
    IN_REVIEW           = "in_review"
    REVISION_REQUESTED  = "revision_requested"
    APPROVED            = "approved"
    LOCKED              = "locked"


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
# Association Tables
# -------------------------------------------------------------------------

section_reviewers_association = Table(
    'section_reviewers_association',
    Base.metadata,
    Column('section_id', BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), primary_key=True),
    Column('user_id', BigInteger, primary_key=True),
    schema='protocol'
)


class ProtocolSection(Base):
    __tablename__ = "protocol_sections"
    __table_args__ = (
        UniqueConstraint('protocol_id', 'section_type', 'section_number', name='uq_protocol_section'),
        {'schema': 'protocol'}
    )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id     = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    section_type    = Column(Enum(SectionType, schema='protocol'), nullable=False)
    section_number  = Column(String(50), nullable=False)  # e.g., "1.1", "2.3.1"
    title           = Column(String(255), nullable=False)
    status          = Column(Enum(SectionStatus, schema='protocol'), nullable=False, default=SectionStatus.NOT_STARTED)
    
    # Current version tracking
    current_version_id = Column(BigInteger, ForeignKey('protocol.section_content_versions.id'))
    latest_approved_version_id = Column(BigInteger, ForeignKey('protocol.section_content_versions.id'))
    
    # Configuration for AI agents
    background_info = Column(Text)  # Additional context for AI agents
    prompt_template = Column(Text)  # Kitsa-provided prompt template
    
    # Lock mechanism
    is_locked = Column(Boolean, default=False)
    locked_by = Column(BigInteger)
    locked_at = Column(DateTime(timezone=True))
    
    # Relationships
    protocol                = relationship("MyProtocol", back_populates="sections")
    content_versions        = relationship("SectionContentVersion", back_populates="section", cascade="all, delete-orphan", foreign_keys="SectionContentVersion.section_id")
    current_version         = relationship("SectionContentVersion", foreign_keys=[current_version_id], post_update=True)
    latest_approved_version = relationship("SectionContentVersion", foreign_keys=[latest_approved_version_id], post_update=True)
    approval_history        = relationship("SectionApprovalHistory", back_populates="section", cascade="all, delete-orphan")
    ai_agent_sessions       = relationship("AIAgentSession", back_populates="section", cascade="all, delete-orphan")
    comments                = relationship("SectionComment", back_populates="section", cascade="all, delete-orphan")
    workflow_history        = relationship("SectionWorkflowHistory", back_populates="section", cascade="all, delete-orphan")



class SectionContentVersion(Base):
    __tablename__ = "section_content_versions"
    __table_args__ = (
        UniqueConstraint('section_id', 'version_number', name='uq_section_content_version'),
        {'schema': 'protocol'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
    
    # Version details
    version_number = Column(Integer, nullable=False)
    version_name = Column(String(100))  # Optional human-readable name like "Initial Draft", "Post-Review v1"
    status = Column(Enum(ContentVersionStatus, schema='protocol'), nullable=False, default=ContentVersionStatus.DRAFT)
    
    # Content
    content = Column(Text, nullable=False)  # The actual section content
    ai_generated_content = Column(Text)  # Original AI-generated content if applicable
    content_summary = Column(Text)  # Brief summary of changes in this version
    
    # Source tracking
    source_type = Column(String(50))  # 'manual', 'ai_generated', 'imported'
    ai_agent_session_id = Column(BigInteger, ForeignKey('protocol.ai_agent_sessions.id'))
    
    # Status flags
    is_current = Column(Boolean, default=False)  # Is this the current working version?
    is_approved = Column(Boolean, default=False)  # Has this version been approved?
    is_published = Column(Boolean, default=False)  # Is this version published/finalized?
    
    # Relationships
    section = relationship("ProtocolSection", back_populates="content_versions", foreign_keys=[section_id])
    ai_agent_session = relationship("AIAgentSession")
    approval_history = relationship("SectionApprovalHistory", back_populates="content_version", cascade="all, delete-orphan")

class SectionApprovalHistory(Base):
    __tablename__ = "section_approval_history"
    __table_args__ = {'schema': 'protocol'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
    content_version_id = Column(BigInteger, ForeignKey('protocol.section_content_versions.id', ondelete="CASCADE"), nullable=False)
    
    # Approval action details
    action = Column(Enum(ApprovalAction, schema='protocol'), nullable=False)
    performed_by = Column(BigInteger, nullable=False)
    performed_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
    # Status changes
    from_status = Column(Enum(ContentVersionStatus, schema='protocol'))
    to_status = Column(Enum(ContentVersionStatus, schema='protocol'))
    
    # Approval details
    reviewer_comments = Column(Text)
    suggested_changes = Column(JSONB)  # Structured change suggestions
    approval_notes = Column(Text)
    
    # Assignment/routing
    assigned_to = Column(BigInteger)  # For reassignment actions
    due_date = Column(DateTime(timezone=True))  # When review is due
    
    # Priority and categorization
    priority = Column(String(20), default='normal')  # low, normal, high, urgent
    approval_type = Column(String(50))  # content_review, technical_review, final_approval
    
    # Relationships
    section = relationship("ProtocolSection", back_populates="approval_history")
    content_version = relationship("SectionContentVersion", back_populates="approval_history")

class SectionWorkflowHistory(Base):
    __tablename__ = "section_workflow_history"
    __table_args__ = {'schema': 'protocol'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
    action = Column(Enum(WorkflowAction, schema='protocol'), nullable=False)
    performed_by = Column(BigInteger, nullable=False)
    performed_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
    # Action details
    from_status = Column(Enum(SectionStatus, schema='protocol'))
    to_status = Column(Enum(SectionStatus, schema='protocol'))
    comments = Column(Text)
    suggested_edits = Column(JSONB)  # Structured edit suggestions
    
    # Version tracking
    section_version     = Column(Integer)
    content_snapshot    = Column(Text)  # Snapshot of content at this point
    
    # Relationships
    section = relationship("ProtocolSection", back_populates="workflow_history")



class SectionComment(Base):
    __tablename__ = "section_comments"
    __table_args__ = {'schema': 'protocol'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
    content_version_id = Column(BigInteger, ForeignKey('protocol.section_content_versions.id', ondelete="CASCADE"))
    parent_id = Column(BigInteger, ForeignKey('protocol.section_comments.id', ondelete="CASCADE"))
    
    comment_text = Column(Text, nullable=False)
    
    # For inline comments
    content_reference = Column(JSONB)  # {start_pos: X, end_pos: Y, text: "referenced text"}
    
    # Relationships
    section = relationship("ProtocolSection", back_populates="comments")
    content_version = relationship("SectionContentVersion")
    parent = relationship("SectionComment", remote_side=[id], backref="replies")