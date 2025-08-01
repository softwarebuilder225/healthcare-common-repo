from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid
from uuid import uuid4

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.protocol.enum import (ContentVersionStatus, ApprovalAction, SectionStatus, WorkflowStageType,
                                                    WorkflowStatus, WorkflowAction, ContentLockStatus, CommentType, WorkflowType)


#### TO FINALIZE

######################################################################
############## Master Workflow Definition Tables #####################
######################################################################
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
    
    # Workflow configuration
    stages_config       = Column(JSONB)  # JSON structure defining stages and their properties


class WorkflowStage(Base):
    """Stages within a workflow definition"""
    __tablename__   = "workflow_stages"
    __table_args__  = {'schema': 'protocol'}
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    workflow_definition_id      = Column(BigInteger, ForeignKey('protocol.workflow_definitions.id', ondelete="CASCADE"), nullable=False)
    
    stage_name                  = Column(String(100), nullable=False)
    stage_type                  = Column(Enum(WorkflowStageType, values_callable=lambda x: [e.value for e in x], schema='protocol'), nullable=False)
    stage_order                 = Column(Integer, nullable=False)  # 1, 2, 3, etc.
    
    # Stage configuration
    description                 = Column(Text)
    is_required                 = Column(Boolean, default=True)
    can_skip                    = Column(Boolean, default=False)
    
    # Assignment rules
    min_approvers               = Column(Integer, default=1)
    max_approvers               = Column(Integer, default=1)


######################################################################
############## Section-Specific Workflow Implementation ##############
######################################################################
class WorkflowStageInstance(Base):
    """Protocol section specific workflow stage instances"""
    __tablename__   = "workflow_stage_instances"
    __table_args__  = {'schema': 'protocol'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id                  = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
    workflow_stage_id           = Column(BigInteger, ForeignKey('protocol.workflow_stages.id'), nullable=False)


    #assignment details
    assigner_id                 = Column(BigInteger, nullable=False)
    assignee_id                 = Column(BigInteger, nullable=False) 
    status                      = Column(Enum(WorkflowStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'), default=WorkflowStatus.NOT_STARTED)

    additional_metadata         = Column(JSONB)  # Additional workflow-specific data


######################################################################
######### Content Management with Versioning and Locking #############
######################################################################
class SectionContentVersion(Base):
    __tablename__   = "section_content_versions"
    __table_args__  = {'schema': 'protocol'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id              = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
    
    version_number          = Column(Integer, nullable=False)
    version_name            = Column(String(100))           # "Initial Draft", "Post-Review v1", etc.
    content                 = Column(Text, nullable=False)
    
    # Version status
    is_current              = Column(Boolean, default=False)
    status                  = Column(Enum(ContentVersionStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'), nullable=False)
    
    # Content locking
    lock_status             = Column(Enum(ContentLockStatus, values_callable=lambda x: [e.value for e in x], schema='protocol'), default=ContentLockStatus.UNLOCKED)
    locked_by               = Column(BigInteger)


##############################################
######## Comments and Feedback System ######## 
##############################################
class SectionContentComment(Base):
    """Comments on section content versions"""
    __tablename__   = "section_content_comments"
    __table_args__  = {'schema': 'protocol'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    content_version_id      = Column(BigInteger, ForeignKey('protocol.section_content_versions.id', ondelete="CASCADE"), nullable=False)
    
    commenter_id            = Column(BigInteger, nullable=False)
    comment_text            = Column(Text, nullable=False)
    comment_type            = Column(Enum(CommentType, values_callable=lambda x: [e.value for e in x], schema='protocol'), default=CommentType.GENERAL)

    # For inline comments
    content_reference       = Column(JSONB) # {start_pos: X, end_pos: Y, text: "referenced text"}

    # Status and resolution
    is_resolved             = Column(Boolean, default=False)
    resolution_note         = Column(Text)
    resolved_by             = Column(BigInteger)


######################################################
############## Approval Audit History ################
######################################################
class SectionAuditHistory(Base):
    __tablename__   = "section_audit_history"
    __table_args__  = {'schema': 'protocol'}
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id                  = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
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
    action_metadata             = Column(JSONB)  # Additional context for the action

######################################################
######## Current Approval Status Tracking ############
######################################################

class SectionApprovalStatus(Base):
    """Current approval status for easy querying"""
    __tablename__   = "section_approval_status"
    __table_args__  = {'schema': 'protocol'}
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id              = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="CASCADE"), nullable=False)
    approver_id             = Column(BigInteger, nullable=False)
    status                  = Column(String(20), nullable=False)  # approved, rejected, pending
    comments                = Column(Text)