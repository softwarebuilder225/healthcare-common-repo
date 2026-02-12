"""
My Trial Teams - Team-based permission management

Teams allow grouping users for easier permission management:
- Create teams (e.g., "Protocol Writers", "Medical Reviewers", "Regulatory Team")
- Grant permissions to teams instead of individual users
- Users inherit all permissions from their teams
- Individual permissions can override team permissions (DENY always wins)

Note: Teams are trial-scoped (no org_id in team table), allowing cross-org collaboration.
Permission levels: DENY < NONE < VIEW < MEMBER < ADMIN
"""

from sqlalchemy import Column, String, Boolean, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from common.sqlalchemy_models.base_class import Base


# -------------------------------------------------------------------------
# Team Management
# -------------------------------------------------------------------------

class MyTrialTeam(Base):
    """
    Teams for organizing users and managing permissions
    Teams are trial-scoped (no org_id), allowing cross-org collaboration
    """
    __tablename__ = "my_trial_teams"
    __table_args__ = (
        UniqueConstraint('trial_id', 'name', name='uq_my_trial_team_name'),
        {'schema': 'my_trials'}
    )

    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id        = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    
    name            = Column(String(200), nullable=False)  # e.g., "Protocol Writers"
    description     = Column(Text)
    
    is_active       = Column(Boolean, default=True)
    
    # Metadata
    created_by_user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    created_at         = Column(DateTime(timezone=True), default=func.now())
    updated_at         = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    
    # Relationships
    members         = relationship("MyTrialTeamMember", back_populates="team", cascade="all, delete-orphan")


class MyTrialTeamMember(Base):
    """
    Team membership - users belong to teams
    Include org_id to track which organization the user belongs to
    """
    __tablename__ = "my_trial_team_members"
    __table_args__ = (
        UniqueConstraint('team_id', 'user_id', 'org_id', name='uq_my_trial_team_member'),
        {'schema': 'my_trials'}
    )

    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    team_id         = Column(BigInteger, ForeignKey('my_trials.my_trial_teams.id', ondelete="CASCADE"), nullable=False)
    user_id         = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    org_id          = Column(BigInteger, ForeignKey('users.organizations.id', ondelete="CASCADE"), nullable=False)
    
    # Metadata
    added_by_user_id = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    added_at         = Column(DateTime(timezone=True), default=func.now())
    is_active        = Column(Boolean, default=True)
    
    # Relationships
    team            = relationship("MyTrialTeam", back_populates="members")


# -------------------------------------------------------------------------
# Team-Based Permissions (one table per hierarchy level)
# -------------------------------------------------------------------------

class MyTrialTeamAccess(Base):
    """Team permissions at TRIAL level"""
    __tablename__ = "my_trial_team_access"
    __table_args__ = (
        UniqueConstraint('trial_id', 'team_id', name='uq_my_trial_team_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    team_id                 = Column(BigInteger, ForeignKey('my_trials.my_trial_teams.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum('deny', 'none', 'view', 'member', 'admin', 
                                         name='access_level', schema='my_trials'), 
                                    nullable=False, default="view")
    
    # Metadata
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    notes                   = Column(Text)


class MyTrialTeamModuleAccess(Base):
    """Team permissions at MODULE level"""
    __tablename__ = "my_trial_team_module_access"
    __table_args__ = (
        UniqueConstraint('module_id', 'team_id', name='uq_my_trial_team_module_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    team_id                 = Column(BigInteger, ForeignKey('my_trials.my_trial_teams.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum('deny', 'none', 'view', 'member', 'admin', 
                                         name='access_level', schema='my_trials'), 
                                    nullable=False, default="view")
    
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    notes                   = Column(Text)


class MyTrialTeamDeliverableAccess(Base):
    """Team permissions at DELIVERABLE level"""
    __tablename__ = "my_trial_team_deliverable_access"
    __table_args__ = (
        UniqueConstraint('deliverable_id', 'team_id', name='uq_my_trial_team_deliverable_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    team_id                 = Column(BigInteger, ForeignKey('my_trials.my_trial_teams.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum('deny', 'none', 'view', 'member', 'admin', 
                                         name='access_level', schema='my_trials'), 
                                    nullable=False, default="view")
    
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    notes                   = Column(Text)


class MyTrialTeamSectionAccess(Base):
    """Team permissions at SECTION level"""
    __tablename__ = "my_trial_team_section_access"
    __table_args__ = (
        UniqueConstraint('section_id', 'team_id', name='uq_my_trial_team_section_access'),
        {'schema': 'my_trials'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete="CASCADE"), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete="CASCADE"), nullable=False)
    deliverable_id          = Column(BigInteger, ForeignKey('my_trials.my_trial_deliverables.id', ondelete="CASCADE"), nullable=False)
    section_id              = Column(BigInteger, ForeignKey('my_trials.my_trial_sections.id', ondelete="CASCADE"), nullable=False)
    team_id                 = Column(BigInteger, ForeignKey('my_trials.my_trial_teams.id', ondelete="CASCADE"), nullable=False)
    
    access_level            = Column(Enum('deny', 'none', 'view', 'member', 'admin', 
                                         name='access_level', schema='my_trials'), 
                                    nullable=False, default="view")
    
    granted_by_user_id      = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    granted_at              = Column(DateTime(timezone=True), default=func.now())
    is_active               = Column(Boolean, default=True)
    notes                   = Column(Text)


# -------------------------------------------------------------------------
# REMOVED: Stage permissions
# -------------------------------------------------------------------------
# Stages are managed through the WORKFLOW system (my_trial_workflow_stage_members),
# NOT through the permission system. Workflow controls process flow (who can work when),
# while permissions control resource access (who can read/write what).
