from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, Float
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects    import postgresql

from datetime import datetime, timezone

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.protocol.enum import (ContentVersionStatus, SectionStatus, WorkflowStageType,
                                                    WorkflowStatus, WorkflowAction, ContentLockStatus, WorkflowType)

# Master Workflow Definition Tables
class WorkflowDefinition(Base):
    """Master table for workflow definitions - reusable templates"""
    __tablename__   = "workflow_definitions"
    __table_args__  = {'schema': 'protocol'}
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    name                = Column(String(100), nullable=False)
    description         = Column(Text)
    workflow_type       = Column(Enum(WorkflowType, values_callable=lambda x: [e.value for e in x], schema='protocol'), nullable=False)

    is_active           = Column(Boolean, default=True)
    is_default          = Column(Boolean, default=False)
    
    # Workflow stage configuration
    stages_config       = Column(postgresql.JSONB, server_default='{}')
    
    # Relationships
    workflow_stages     = relationship("WorkflowStage", back_populates="workflow_definition", cascade="all, delete-orphan", passive_deletes=True)
    protocols           = relationship("MyProtocol", back_populates="workflow_definition", passive_deletes=True)


class WorkflowStage(Base):
    """Stages within a workflow definition"""
    __tablename__   = "workflow_stages"
    __table_args__  = {'schema': 'protocol'}
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    workflow_definition_id      = Column(BigInteger, ForeignKey('protocol.workflow_definitions.id', ondelete="CASCADE"), nullable=False)
    
    stage_name                  = Column(String(100), nullable=False)
    stage_type                  = Column(Enum(WorkflowStageType, values_callable=lambda x: [e.value for e in x], schema='protocol'), nullable=False)
    stage_order                 = Column(Integer, nullable=False)  # 1, 2, 3, etc.
    
    description                 = Column(Text)
    is_required                 = Column(Boolean, default=True)
    can_skip                    = Column(Boolean, default=False)
    
    # Assignment rules
    min_approvers               = Column(Integer, default=1)
    max_approvers               = Column(Integer, default=1)
    
    # Relationships
    workflow_definition         = relationship("WorkflowDefinition", back_populates="workflow_stages", passive_deletes=True)
    workflow_stage_instances    = relationship("WorkflowStageInstance", back_populates="workflow_stage", cascade="all, delete-orphan", passive_deletes=True)


# Section-Specific Workflow Implementation
class WorkflowStageInstance(Base):
    """Protocol section specific workflow stage instances"""
    __tablename__   = "workflow_stage_instances"
    __table_args__  = {'schema': 'protocol'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id                 = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    section_id                  = Column(BigInteger, ForeignKey('protocol.section_list.id', ondelete="CASCADE"), nullable=False)
    workflow_stage_id           = Column(BigInteger, ForeignKey('protocol.workflow_stages.id', ondelete="CASCADE"), nullable=False)

    #assignment details
    member_ids                  = Column(ARRAY(BigInteger), nullable=False)
    status                      = Column(Enum(WorkflowStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'), default=WorkflowStatus.NOT_STARTED)
    is_current                  = Column(Boolean, default=False)
    is_editable                 = Column(Boolean, default=False)

    additional_metadata         = Column(postgresql.JSONB, server_default='{}')
    
    # Relationships
    protocol                    = relationship("MyProtocol", back_populates="workflow_stage_instances", passive_deletes=True)
    section                     = relationship("SectionList", back_populates="workflow_stage_instances", passive_deletes=True)
    workflow_stage              = relationship("WorkflowStage", back_populates="workflow_stage_instances", passive_deletes=True)


# Content Management with Versioning and Locking
class SectionContentVersion(Base):
    __tablename__   = "section_content_versions"
    __table_args__  = {'schema': 'protocol'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id              = Column(BigInteger, ForeignKey('protocol.section_list.id', ondelete="CASCADE"), nullable=False)
    
    version_number          = Column(Integer, nullable=False)
    version_name            = Column(String(100))           # "Initial Draft", "Post-Review v1", etc.
    content                 = Column(Text, nullable=False)
    
    # Version status
    is_current              = Column(Boolean, default=False)
    status                  = Column(Enum(ContentVersionStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'), nullable=False)
    
    # Content locking
    is_locked               = Column(Boolean, default=False)
    locked_by               = Column(BigInteger)
    
    # Relationships
    section                 = relationship("SectionList", back_populates="content_versions", passive_deletes=True)
    comments                = relationship("SectionContentComment", back_populates="content_version", cascade="all, delete-orphan", passive_deletes=True)
    comment_anchors         = relationship("CommentAnchor", back_populates="content_version", cascade="all, delete-orphan", passive_deletes=True)

# Comments and Feedback System
class SectionContentComment(Base):
    """Threaded comments on section content versions"""
    __tablename__   = "section_content_comments"
    __table_args__  = {'schema': 'protocol'}
    
    # Primary identification
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Comment hierarchy - KEY FIELDS for threading
    parent_comment_id       = Column(BigInteger, ForeignKey('protocol.section_content_comments.id', ondelete="CASCADE"), nullable=True)
    root_comment_id         = Column(BigInteger, ForeignKey('protocol.section_content_comments.id', ondelete="CASCADE"), nullable=True)
    depth_level             = Column(Integer, default=0)  # 0 = root comment, 1 = first reply, 2 = reply to reply, etc.
    
    # Comment content
    comment_type            = Column(String(50), nullable=False)  # comment, feedback
    commenter_id            = Column(BigInteger, nullable=False)
    comment_text            = Column(Text, nullable=False)
    
    # Threading and ordering
    thread_position         = Column(Integer, default=0)  # Position within the thread for consistent ordering
    reply_count             = Column(Integer, default=0)  # Cached count of direct replies
    
    # Status and resolution
    is_resolved             = Column(Boolean, default=False)
    resolution_note         = Column(Text)
    resolved_by             = Column(BigInteger)
    resolved_at             = Column(DateTime(timezone=True))
    
    # Simple engagement metrics
    is_edited               = Column(Boolean, default=False)
    edited_by               = Column(BigInteger)
    edited_at               = Column(DateTime(timezone=True))
    
    # Soft delete (recommended for comments)
    is_deleted              = Column(Boolean, default=False)
    deleted_by              = Column(BigInteger)
    deleted_at              = Column(DateTime(timezone=True))
    
    # Metadata for future extensibility
    additional_metadata     = Column(postgresql.JSONB, server_default='{}')
    
    # Relationships - Fixed with explicit foreign_keys
    parent_comment          = relationship("SectionContentComment", remote_side=[id], foreign_keys=[parent_comment_id], backref="child_comments", passive_deletes=True)
    root_comment            = relationship("SectionContentComment", remote_side=[id], foreign_keys=[root_comment_id], passive_deletes=True)
    anchors                 = relationship("CommentAnchor", back_populates="comment", cascade="all, delete-orphan", passive_deletes=True)


class CommentAnchor(Base):
    """Enhanced comment anchors for positioning comments within content"""
    __tablename__   = "comment_anchors"
    __table_args__  = {'schema': 'protocol'}
    
    # Primary identification
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    comment_id              = Column(BigInteger, ForeignKey('protocol.section_content_comments.id', ondelete="CASCADE"), nullable=False)
    content_version_id      = Column(BigInteger, ForeignKey('protocol.section_content_versions.id', ondelete="CASCADE"), nullable=False)
    
    # Position data for inline comments
    absolute_start          = Column(Integer, nullable=False)
    absolute_end            = Column(Integer, nullable=False)
    highlighted_text        = Column(Text)  # The actual text that was highlighted/referenced
    
    # Enhanced content reference
    content_reference       = Column(postgresql.JSONB, server_default='{}')  # Additional context like paragraph, section, etc.
    
    # Status tracking for content changes
    status                  = Column(String(20), default='active')  # active, modified, relocated, orphaned
    confidence_score        = Column(Float, default=1.0)

    # Position history and verification
    last_verified_at        = Column(DateTime(timezone=True))
    position_history        = Column(postgresql.JSONB, server_default='[]')  # Keep track of position changes over time
    
    
    # Relationships
    comment                 = relationship("SectionContentComment", back_populates="anchors", passive_deletes=True)
    content_version         = relationship("SectionContentVersion", back_populates="comment_anchors", passive_deletes=True)


# Section Event Logs
class SectionEventLog(Base):
    __tablename__   = "section_event_log"
    __table_args__  = {'schema': 'protocol'}
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id                  = Column(BigInteger, ForeignKey('protocol.section_list.id', ondelete="CASCADE"), nullable=False)
    content_version_id          = Column(BigInteger, ForeignKey('protocol.section_content_versions.id', ondelete="CASCADE"))
    
    # Action details
    action                      = Column(Enum(WorkflowAction, values_callable=lambda x: [e.value for e in x], schema='protocol'), nullable=False)
    user_id                     = Column(BigInteger, nullable=False)

    # State changes
    from_stage_id               = Column(BigInteger, ForeignKey('protocol.workflow_stages.id'))
    to_stage_id                 = Column(BigInteger, ForeignKey('protocol.workflow_stages.id'))
    from_status                 = Column(Enum(WorkflowStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'))
    to_status                   = Column(Enum(WorkflowStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'))
    
    # Action context
    comments                    = Column(Text)
    action_metadata             = Column(postgresql.JSONB, server_default='{}')  # Additional context for the action
    
    # Relationships
    section                     = relationship("SectionList", back_populates="event_logs", passive_deletes=True)
    content_version             = relationship("SectionContentVersion", passive_deletes=True)
    from_stage                  = relationship("WorkflowStage", foreign_keys=[from_stage_id], passive_deletes=True)
    to_stage                    = relationship("WorkflowStage", foreign_keys=[to_stage_id], passive_deletes=True)