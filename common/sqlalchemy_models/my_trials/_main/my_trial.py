"""
My Trial - Main hierarchy models

5-Level Hierarchy:
1. Trial → 2. Module → 3. Deliverable → 4. Section → 5. Stage
"""

from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Float
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.sql import text, func
from datetime import datetime, timezone
import uuid

from common.sqlalchemy_models.base_class import Base
from .enum import TrialStatus, ModuleType, DeliverableType, SectionType, WorkflowStageType, WorkflowType


# -------------------------------------------------------------------------
# Level 1: Clinical Trial (Master)
# -------------------------------------------------------------------------

class MyTrial(Base):
    """
    Master Clinical Trial - organization agnostic
    Top level of the hierarchy
    """
    __tablename__ = "my_trials"
    __table_args__ = (
        UniqueConstraint('trial_uq_id', name='uq_my_trials_trial_uq_id'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_uq_id             = Column(String(16), nullable=False, unique=True)
    
    # Trial identifiers
    trial_display_id        = Column(String(255))
    trial_version           = Column(String(100))
    trial_identifiers       = Column(ARRAY(String))
    trial_title             = Column(String(512))
    official_title          = Column(String(512))
    
    # Trial info
    conditions              = Column(ARRAY(String))
    interventions           = Column(ARRAY(String))
    phase                   = Column(String(50))
    study_type              = Column(String(100))
    primary_sponsors        = Column(ARRAY(String))
    all_sponsors            = Column(ARRAY(String))
    study_duration          = Column(String(100))
    target_enrollment       = Column(Integer)
    
    brief_summary           = Column(Text)
    detailed_description    = Column(Text)
    
    status                  = Column(Enum(TrialStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, default="initialized")
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    modules                 = relationship("MyTrialModule", back_populates="trial", cascade="all, delete-orphan", passive_deletes=True)
    trial_users             = relationship("MyTrialUser", cascade="all, delete-orphan", passive_deletes=True)
    trial_access            = relationship("MyTrialUserTrialAccess", back_populates="trial", cascade="all, delete-orphan", passive_deletes=True)
    data_hub_documents      = relationship("MyTrialDataHub", back_populates="trial", cascade="all, delete-orphan", passive_deletes=True)
    kb_associations         = relationship("KnowledgeBaseAssociations", back_populates="trial", cascade="all, delete-orphan", passive_deletes=True)
    
    @classmethod
    def generate_trial_id(cls):
        return f"kt-{uuid.uuid4().hex[:8]}"


# -------------------------------------------------------------------------
# Level 2: Trial Module
# -------------------------------------------------------------------------

class MyTrialModule(Base):
    """
    Module within a trial (pre-screening, site selection, deliverables, etc.)
    Second level of hierarchy
    """
    __tablename__ = "my_trial_modules"
    __table_args__ = (
        UniqueConstraint('trial_id', 'module_type', name='uq_my_trial_modules_trial_type'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    
    module_type             = Column(Enum(ModuleType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), 
                                    nullable=False)
    module_name             = Column(String(255), nullable=False)
    module_description      = Column(Text)
    sequence_order           = Column(Integer, nullable=True)
    
    is_active               = Column(Boolean, default=True)
    status                  = Column(Enum(TrialStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, default="initialized")
    
    module_config           = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    trial                   = relationship("MyTrial", back_populates="modules", passive_deletes=True)
    deliverables            = relationship("MyTrialDeliverable", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    module_access           = relationship("MyTrialUserModuleAccess", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    data_hub_associations   = relationship("MyTrialDataHubAssociations", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    kb_associations         = relationship("KnowledgeBaseAssociations", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    site_selection_sites         = relationship("MySiteSelectionSites", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    site_selection_documents     = relationship("SiteSelectionDocument", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    feasibility_forms            = relationship("FeasibilityFormTrial", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    site_team_member_associations = relationship("MySiteTeamMemberAssociation", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)


# -------------------------------------------------------------------------
# Level 3: Trial Deliverable
# -------------------------------------------------------------------------

class MyTrialDeliverable(Base):
    """
    Deliverable within a module (protocol, CSR, feasibility report, etc.)
    Third level of hierarchy
    """
    __tablename__ = "my_trial_deliverables"
    __table_args__ = (
        UniqueConstraint('module_id', 'deliverable_type', name='uq_my_trial_deliverables_module_deliverable_type'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    # TODO: Refactor - workflow_definitions table deleted, use RefStages instead
    # workflow_definition_id  = Column(BigInteger, ForeignKey('my_trials.workflow_definitions.id'), nullable=True)
    
    deliverable_type        = Column(Enum(DeliverableType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False)
    deliverable_name        = Column(String(255), nullable=False)
    deliverable_description = Column(Text)    
    
    is_active               = Column(Boolean, default=True)
    status                  = Column(Enum(TrialStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, default="initialized")
    
    stage                   = Column(String(100))
    category                = Column(String(100))
    sequence_order           = Column(Integer)
    
    deliverable_config      = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    module                  = relationship("MyTrialModule", back_populates="deliverables", passive_deletes=True)
    # TODO: Refactor - WorkflowDefinition class deleted, use RefStages instead
    # workflow_definition     = relationship("WorkflowDefinition", passive_deletes=True)
    sections                = relationship("MyTrialSection", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    deliverable_access      = relationship("MyTrialUserDeliverableAccess", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    deliverable_context     = relationship("MyTrialDeliverableContext", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    conversations           = relationship("Conversation", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    shared_conversations    = relationship("SharedConversation", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    section_agent_settings  = relationship("SectionAgentSettings", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    kb_associations         = relationship("KnowledgeBaseAssociations", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    data_hub_associations   = relationship("MyTrialDataHubAssociations", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)


class MyTrialDeliverableContext(Base):
    __tablename__ = "my_trial_deliverable_context"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id      = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    
    # Context fields
    info_type               = Column(String(50), nullable=False)  # e.g., "background", "rationale", "documentation"
    info_content            = Column(Text)
    info_metadata           = Column(JSONB, server_default=text("'{}'::jsonb"))
    
    # Metadata
    notes               = Column(Text)
    tags                = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    
    # Relationships
    deliverable = relationship("MyTrialDeliverable", back_populates="deliverable_context", passive_deletes=True)



# -------------------------------------------------------------------------
# Level 4: Trial Section
# -------------------------------------------------------------------------

class MyTrialSection(Base):
    """
    Section within a deliverable (introduction, methods, results, etc.)
    Fourth level of hierarchy
    """
    __tablename__ = "my_trial_sections"
    __table_args__ = (
        UniqueConstraint('deliverable_id', 'section_type', name='uq_my_trial_sections_deliverable_section_type'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    
    section_type            = Column(Enum(SectionType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False)
    section_name            = Column(String(255), nullable=False)
    section_description     = Column(Text)

    workflow_id             = Column(Integer, nullable=True)
    workflow_type           = Column(Enum(WorkflowType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=True)

    is_active               = Column(Boolean, default=True)
    status                  = Column(Enum(TrialStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, default="initialized")
    
    sequence_order           = Column(Integer)
    
    section_config          = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    deliverable             = relationship("MyTrialDeliverable", back_populates="sections", passive_deletes=True)
    stages                  = relationship("MyTrialStage", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    section_access          = relationship("MyTrialUserSectionAccess", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    section_context         = relationship("MyTrialSectionContext", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    kb_associations         = relationship("KnowledgeBaseAssociations", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    
    # Legacy section relationships (migrated from old SectionList)
    agent_settings              = relationship("SectionAgentSettings", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    stage_contents              = relationship("StageContent", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    agent_states                = relationship("AgentState", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    stage_content_associations  = relationship("StageContentAssociation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    direct_content_blocks       = relationship("DirectContentBlock", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    conversations               = relationship("Conversation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    shared_conversations        = relationship("SharedConversation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)




class MyTrialSectionContext(Base):
    """Context information for trial sections."""
    __tablename__ = "my_trial_section_context"
    __table_args__ = {'schema': 'my_trials'}
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id      = Column(BigInteger, ForeignKey("my_trials.my_trial_sections.id", ondelete="CASCADE"), nullable=False)

    info_type               = Column(String(50), nullable=False)  # e.g., "background", "rationale", "documentation"
    info_content            = Column(Text)
    info_metadata           = Column(JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    section = relationship("MyTrialSection", back_populates="section_context", passive_deletes=True)




# -------------------------------------------------------------------------
# Level 5: Trial Section Stage
# -------------------------------------------------------------------------

class MyTrialStage(Base):
    """
    Stage within a section (draft, review, approval, etc.)
    Fifth and most granular level of hierarchy
    """
    __tablename__ = "my_trial_stages"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    section_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=False)
    
    workflow_id             = Column(Integer, nullable=False)
    stage_type              = Column(Enum(WorkflowStageType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False)
    stage_name              = Column(String(255), nullable=False)
    stage_description       = Column(Text)
    sequence_order          = Column(Integer)
    
    is_active               = Column(Boolean, default=True)
    is_current              = Column(Boolean, default=False, nullable=False, server_default='false')
    is_locked               = Column(Boolean, default=False, nullable=False, server_default='false')
    locked_by               = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"), nullable=True)
    status                  = Column(String(50))
    
    is_editable             = Column(Boolean, default=False, nullable=False, server_default='false')
    needs_feedback          = Column(Boolean, default=False, nullable=False, server_default='false')
    needs_comment           = Column(Boolean, default=False, nullable=False, server_default='false')
    needs_content           = Column(Boolean, default=False, nullable=False, server_default='false')
    is_skippable            = Column(Boolean, default=False, nullable=False, server_default='false')
    min_approvers           = Column(Integer, default=1, nullable=False, server_default='1')
    max_approvers           = Column(Integer, default=1, nullable=False, server_default='1')
    workflow_actions        = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    section                 = relationship("MyTrialSection", back_populates="stages", passive_deletes=True)
    stage_access            = relationship("MyTrialUserStageAccess", back_populates="stage", cascade="all, delete-orphan", passive_deletes=True)
    locked_by_user          = relationship("User", foreign_keys=[locked_by], back_populates="locked_stages", passive_deletes=True)
