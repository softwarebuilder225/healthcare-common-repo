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
from .enum import TrialStatus, ModuleType, AccessLevel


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
    nct_id                  = Column(String(20))
    eudract_number          = Column(String(20))
    trial_identifier        = Column(String(255), nullable=False)
    trial_title             = Column(String(512), nullable=False)
    trial_acronym           = Column(String(100))
    
    # Trial info
    conditions              = Column(ARRAY(String))
    interventions           = Column(ARRAY(String))
    phase                   = Column(String(50))
    study_type              = Column(String(100))
    primary_sponsor         = Column(String(255))
    sponsors                = Column(ARRAY(String))
    
    brief_summary           = Column(Text)
    detailed_description    = Column(Text)
    
    status                  = Column(Enum(TrialStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), 
                                    nullable=False, default="draft")
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    modules                 = relationship("MyTrialModule", back_populates="trial", cascade="all, delete-orphan", passive_deletes=True)
    trial_access            = relationship("MyTrialAccess", back_populates="trial", cascade="all, delete-orphan", passive_deletes=True)
    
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
    
    is_active               = Column(Boolean, default=True)
    status                  = Column(String(50))
    
    module_config           = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    trial                   = relationship("MyTrial", back_populates="modules", passive_deletes=True)
    deliverables            = relationship("MyTrialDeliverable", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)
    module_access           = relationship("MyTrialModuleAccess", back_populates="module", cascade="all, delete-orphan", passive_deletes=True)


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
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    
    deliverable_type        = Column(String(100), nullable=False)  # From DeliverableType enum
    deliverable_name        = Column(String(255), nullable=False)
    deliverable_description = Column(Text)
    
    version_number          = Column(Float)
    version_name            = Column(String(100))
    
    is_active               = Column(Boolean, default=True)
    status                  = Column(String(50))
    
    stage                   = Column(String(100))
    category                = Column(String(100))
    display_order           = Column(Integer)
    
    deliverable_config      = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    module                  = relationship("MyTrialModule", back_populates="deliverables", passive_deletes=True)
    sections                = relationship("MyTrialSection", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)
    deliverable_access      = relationship("MyTrialDeliverableAccess", back_populates="deliverable", cascade="all, delete-orphan", passive_deletes=True)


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
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    
    section_type            = Column(String(100), nullable=False)  # From SectionType enum
    section_name            = Column(String(255), nullable=False)
    section_description     = Column(Text)
    
    is_active               = Column(Boolean, default=True)
    status                  = Column(String(50))
    
    display_order           = Column(Integer)
    
    section_config          = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    deliverable             = relationship("MyTrialDeliverable", back_populates="sections", passive_deletes=True)
    stages                  = relationship("MyTrialStage", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    section_access          = relationship("MyTrialSectionAccess", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)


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
    
    stage_type              = Column(String(100), nullable=False)  # draft, review, approval, etc.
    stage_name              = Column(String(255), nullable=False)
    stage_description       = Column(Text)
    
    is_active               = Column(Boolean, default=True)
    status                  = Column(String(50))
    
    display_order           = Column(Integer)
    
    stage_config            = Column(JSONB, server_default=text("'{}'::jsonb"))
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                   = Column(Text)
    
    # Relationships
    section                 = relationship("MyTrialSection", back_populates="stages", passive_deletes=True)
    stage_access            = relationship("MyTrialStageAccess", back_populates="stage", cascade="all, delete-orphan", passive_deletes=True)
