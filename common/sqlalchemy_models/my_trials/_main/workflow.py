from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, Float
from sqlalchemy.sql import text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects    import postgresql

from datetime import datetime, timezone

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.my_trials._main.enum import (ContentVersionStatus, SectionStatus, WorkflowStageType,
                                                    WorkflowStatus, WorkflowAction, CommentType)


# =============================================================================
# Approval Workflow Models
# =============================================================================

# Stage Content Management
class StageContent(Base):
    __tablename__   = "stage_content"
    __table_args__  = {'schema': 'my_trials'}

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=True)

    content                 = Column(Text, nullable=False)

    # Relationships
    section                 = relationship("MyTrialSection", back_populates="stage_contents", passive_deletes=True)
    associations            = relationship("StageContentAssociation", back_populates="content", passive_deletes=True)
    comment_anchors         = relationship("StageContentCommentAnchor", back_populates="content", cascade="all, delete-orphan", passive_deletes=True)


# Comments and Feedback System
class StageContentComment(Base):
    """Threaded comments on stage content"""
    __tablename__   = "stage_content_comments"
    __table_args__  = {'schema': 'my_trials'}

    # Primary identification
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)

    # Link to association (stage context for this comment)
    association_id          = Column(BigInteger, ForeignKey('my_trials.stage_content_associations.id', ondelete="CASCADE"), nullable=True)

    # Comment hierarchy - KEY FIELDS for threading
    parent_comment_id       = Column(BigInteger, ForeignKey('my_trials.stage_content_comments.id', ondelete="CASCADE"), nullable=True)
    root_comment_id         = Column(BigInteger, ForeignKey('my_trials.stage_content_comments.id', ondelete="CASCADE"), nullable=True)
    depth_level             = Column(Integer, default=0)  # 0 = root comment, 1 = first reply, 2 = reply to reply, etc.

    # Comment content
    comment_type            = Column(Enum(CommentType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False)
    comment_text            = Column(Text, nullable=False)

    # Threading and ordering
    thread_position         = Column(Integer, default=0)  # Position within the thread for consistent ordering
    reply_count             = Column(Integer, default=0)  # Cached count of direct replies

    # Status and resolution
    is_resolved             = Column(Boolean, default=False)
    resolution_note         = Column(Text)
    resolved_by             = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"), nullable=True)
    resolved_at             = Column(DateTime(timezone=True))

    # Soft delete
    is_deleted              = Column(Boolean, default=False)
    deleted_by              = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"), nullable=True)
    deleted_at              = Column(DateTime(timezone=True))

    # Metadata for future extensibility
    additional_metadata     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    association             = relationship("StageContentAssociation", back_populates="comment_items", passive_deletes=True)
    parent_comment          = relationship("StageContentComment", remote_side=[id], foreign_keys=[parent_comment_id], backref="child_comments", passive_deletes=True)
    root_comment            = relationship("StageContentComment", remote_side=[id], foreign_keys=[root_comment_id], passive_deletes=True)
    anchors                 = relationship("StageContentCommentAnchor", back_populates="comment", cascade="all, delete-orphan", passive_deletes=True)
    resolved_user           = relationship("User", foreign_keys=[resolved_by], backref="comments_resolved", passive_deletes=True)
    deleted_user            = relationship("User", foreign_keys=[deleted_by], backref="comments_deleted", passive_deletes=True)


class StageContentCommentAnchor(Base):
    """Comment anchors for positioning comments within content"""
    __tablename__   = "stage_content_comment_anchors"
    __table_args__  = {'schema': 'my_trials'}

    # Primary identification
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    comment_id              = Column(BigInteger, ForeignKey('my_trials.stage_content_comments.id', ondelete="CASCADE"), nullable=False)
    content_id              = Column(BigInteger, ForeignKey('my_trials.stage_content.id', ondelete="CASCADE"), nullable=False)

    # Position data for inline comments
    absolute_start          = Column(Integer)
    absolute_end            = Column(Integer)
    highlighted_text        = Column(Text)  # The actual text that was highlighted/referenced

    # Enhanced content reference
    content_reference       = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))  # Additional context like paragraph, section, etc.

    # Status tracking for content changes
    status                  = Column(String(20), default='active')  # active, modified, relocated, orphaned
    confidence_score        = Column(Float, default=1.0)

    # Position history and verification
    last_verified_at        = Column(DateTime(timezone=True))
    position_history        = Column(postgresql.JSONB, server_default=text("'[]'::jsonb"))  # Keep track of position changes over time

    # Relationships
    comment                 = relationship("StageContentComment", back_populates="anchors", passive_deletes=True)
    content                 = relationship("StageContent", back_populates="comment_anchors", passive_deletes=True)


# Stage Content Associations (Workflow Event Log)
class StageContentAssociation(Base):
    __tablename__   = "stage_content_associations"
    __table_args__  = {'schema': 'my_trials'}

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=True)
    stage_id                = Column(BigInteger, ForeignKey('my_trials.my_trial_stages.id', ondelete="SET NULL"), nullable=True)
    content_id              = Column(BigInteger, ForeignKey('my_trials.stage_content.id', ondelete="CASCADE"), nullable=True)
    from_stage_id           = Column(BigInteger, ForeignKey('my_trials.my_trial_stages.id', ondelete="SET NULL"), nullable=True)

    # Action details
    action                  = Column(String(200), nullable=False)
    user_id                 = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"), nullable=True)
    is_current              = Column(Boolean, default=False)

    # Action context
    comments                = Column(Text)
    action_metadata         = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))  # Additional context for the action

    # Relationships
    section                 = relationship("MyTrialSection", back_populates="stage_content_associations", passive_deletes=True)
    stage                   = relationship("MyTrialStage", foreign_keys=[stage_id], passive_deletes=True)
    from_stage              = relationship("MyTrialStage", foreign_keys=[from_stage_id], passive_deletes=True)
    content                 = relationship("StageContent", back_populates="associations", passive_deletes=True)
    user                    = relationship("User", back_populates="stage_content_associations", passive_deletes=True)
    comment_items           = relationship("StageContentComment", back_populates="association", passive_deletes=True)


# =============================================================================
# Direct Workflow Models
# =============================================================================

class DirectContentBlock(Base):
    """
    A single content block in a direct-workflow section.
    Each block is independently editable; is_current=False acts as a soft delete.
    """
    __tablename__   = "direct_content_blocks"
    __table_args__  = {'schema': 'my_trials'}

    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id      = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=False)

    title           = Column(String(500), nullable=True)
    content         = Column(Text, nullable=False, server_default='')
    block_type      = Column(String(50), nullable=False, server_default='text')  # text | table | list
    sequence_order  = Column(Integer, nullable=False, server_default='0')
    is_current      = Column(Boolean, nullable=False, server_default='true', default=True)
    is_ai_generated = Column(Boolean, nullable=False, server_default='false', default=False)
    block_metadata  = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    section         = relationship("MyTrialSection", back_populates="direct_content_blocks", passive_deletes=True)
    activity_log    = relationship("DirectContentActivity", back_populates="block", cascade="all, delete-orphan", passive_deletes=True)


class DirectContentActivity(Base):
    """Activity log for direct content blocks — tracks created, edited, deleted, reordered."""
    __tablename__   = "direct_content_activity"
    __table_args__  = {'schema': 'my_trials'}

    id               = Column(BigInteger, primary_key=True, autoincrement=True)
    block_id         = Column(BigInteger, ForeignKey('my_trials.direct_content_blocks.id', ondelete="CASCADE"), nullable=False)
    section_id       = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=False)

    action           = Column(String(100), nullable=False)  # created | edited | deleted | reordered
    user_id          = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"), nullable=True)
    previous_content = Column(Text, nullable=True)          # snapshot before the change
    action_metadata  = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    block            = relationship("DirectContentBlock", back_populates="activity_log", passive_deletes=True)
    section          = relationship("MyTrialSection", passive_deletes=True)
    user             = relationship("User", passive_deletes=True)
