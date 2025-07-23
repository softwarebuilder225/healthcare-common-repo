from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid
from uuid import uuid4

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.protocol.agent import AIAgentSession
from common.sqlalchemy_models.protocol.enum import ContentVersionStatus, ApprovalAction, WorkflowAction, SectionStatus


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
    # section = relationship("ProtocolSection", back_populates="content_versions", foreign_keys=[section_id])
    # ai_agent_session = relationship("AIAgentSession")
    # approval_history = relationship("SectionApprovalHistory", back_populates="content_version", cascade="all, delete-orphan")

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
    # section = relationship("ProtocolSection", back_populates="approval_history")
    # content_version = relationship("SectionContentVersion", back_populates="approval_history")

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
    # section = relationship("ProtocolSection", back_populates="workflow_history")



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
    # section = relationship("ProtocolSection", back_populates="comments")
    # content_version = relationship("SectionContentVersion")
    # parent = relationship("SectionComment", remote_side=[id], backref="replies")



class SectionApproval(Base):
    __tablename__ = "section_approvals"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    section_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("protocol_sections.id"), nullable=False)
    approver_id = Column(SQLAlchemyUUID(as_uuid=True), nullable=False)
    status = Column(String(20), nullable=False)  # approved, rejected, pending
    comments = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    # section = relationship("ProtocolSection", back_populates="approvals")
