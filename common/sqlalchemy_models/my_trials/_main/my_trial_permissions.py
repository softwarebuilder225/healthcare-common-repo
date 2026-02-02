"""
My Trial Permissions - Permission tables for 5-level hierarchy

Permission tables (one per level):
1. TrialAccess → 2. ModuleAccess → 3. DeliverableAccess → 4. SectionAccess → 5. StageAccess
"""

from sqlalchemy import Column, String, Boolean, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from common.sqlalchemy_models.base_class import Base
from .enum import AccessLevel


# -------------------------------------------------------------------------
# Permission Tables - One for each level
# -------------------------------------------------------------------------

class MyTrialAccess(Base):
    """
    Permissions at TRIAL level
    Users with trial access can see the trial exists
    """
    __tablename__ = "my_trial_access"
    __table_args__ = (
        UniqueConstraint('trial_id', 'org_id', 'user_id', name='uq_my_trial_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    
    # User and their organization (both required)
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete="CASCADE"), nullable=False)
    user_id                 = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum(AccessLevel, values_callable=lambda x: [e.value for e in x], schema='my_trials'), 
                                    nullable=False, default="view")
    role                    = Column(String(100))  # e.g., "Principal Investigator", "Sponsor"
    
    is_owner                = Column(Boolean, default=False)  # Trial owner
    
    # Metadata
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    
    notes                   = Column(Text)
    
    # Relationships
    trial                   = relationship("MyTrial", back_populates="trial_access", passive_deletes=True)


class MyTrialModuleAccess(Base):
    """
    Permissions at MODULE level
    Users only see modules they have access to
    """
    __tablename__ = "my_trial_module_access"
    __table_args__ = (
        UniqueConstraint('module_id', 'org_id', 'user_id', name='uq_my_trial_module_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete="CASCADE"), nullable=False)
    user_id                 = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum(AccessLevel, values_callable=lambda x: [e.value for e in x], schema='my_trials'), 
                                    nullable=False, default="view")
    role                    = Column(String(100))
    
    # Metadata
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    
    notes                   = Column(Text)
    
    # Relationships
    module                  = relationship("MyTrialModule", back_populates="module_access", passive_deletes=True)


class MyTrialDeliverableAccess(Base):
    """
    Permissions at DELIVERABLE level
    Users only see deliverables they have access to
    """
    __tablename__ = "my_trial_deliverable_access"
    __table_args__ = (
        UniqueConstraint('deliverable_id', 'org_id', 'user_id', name='uq_my_trial_deliverable_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete="CASCADE"), nullable=False)
    user_id                 = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum(AccessLevel, values_callable=lambda x: [e.value for e in x], schema='my_trials'), 
                                    nullable=False, default="view")
    role                    = Column(String(100))
    
    # Metadata
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    
    notes                   = Column(Text)
    
    # Relationships
    deliverable             = relationship("MyTrialDeliverable", back_populates="deliverable_access", passive_deletes=True)


class MyTrialSectionAccess(Base):
    """
    Permissions at SECTION level
    Users only see sections they have access to
    """
    __tablename__ = "my_trial_section_access"
    __table_args__ = (
        UniqueConstraint('section_id', 'org_id', 'user_id', name='uq_my_trial_section_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    section_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=False)
    
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete="CASCADE"), nullable=False)
    user_id                 = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum(AccessLevel, values_callable=lambda x: [e.value for e in x], schema='my_trials'), 
                                    nullable=False, default="view")
    role                    = Column(String(100))
    
    # Metadata
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    
    notes                   = Column(Text)
    
    # Relationships
    section                 = relationship("MyTrialSection", back_populates="section_access", passive_deletes=True)


class MyTrialStageAccess(Base):
    """
    Permissions at STAGE level (most granular)
    Users only see stages they have access to
    """
    __tablename__ = "my_trial_stage_access"
    __table_args__ = (
        UniqueConstraint('stage_id', 'org_id', 'user_id', name='uq_my_trial_stage_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    section_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=False)
    stage_id                = Column(BigInteger, ForeignKey('my_trials.my_trial_stages.id', ondelete="CASCADE"), nullable=False)
    
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete="CASCADE"), nullable=False)
    user_id                 = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum(AccessLevel, values_callable=lambda x: [e.value for e in x], schema='my_trials'), 
                                    nullable=False, default="view")
    role                    = Column(String(100))
    
    # Metadata
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    
    notes                   = Column(Text)
    
    # Relationships
    stage                   = relationship("MyTrialStage", back_populates="stage_access", passive_deletes=True)
