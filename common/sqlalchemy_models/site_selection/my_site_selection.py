from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Float, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
import uuid

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.site_selection.enum import SiteSelectionStatus, SiteStatus, ActivityType, PriorityType


class MySiteSelection(Base):
    __tablename__ = "my_site_selection"
    __table_args__ = (
        UniqueConstraint('site_selection_uq_id', name='uq_site_selection_my_site_selection'),
        {'schema': 'site_selection'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    site_selection_uq_id        = Column(String(16), nullable=False, unique=True)
    org_id                      = Column(BigInteger, nullable=False)
    trial_id                    = Column(String(255), nullable=False)
    version_name                = Column(String(100), nullable=False)
    status                      = Column(Enum(SiteSelectionStatus, values_callable=lambda x: [e.value for e in x], schema='site_selection'), nullable=False, default="in_progress")

    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(Text)

    # Relationships
    site_trial_info             = relationship("SiteSelectionTrialInfo", back_populates="site_selections", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    site_selection_sites        = relationship("MySiteSelectionSites", back_populates="site_selections", cascade="all, delete-orphan", passive_deletes=True)
    documents                   = relationship("SiteSelectionDocument", back_populates="site_selections", cascade="all, delete-orphan", passive_deletes=True)
    # site_agent_result           = relationship("SiteAgentResults", back_populates="site_selections", cascade="all, delete-orphan", passive_deletes=True)
    team_members                = relationship("SiteSelectionTeamMember", back_populates="site_selection", cascade="all, delete-orphan", passive_deletes=True)
    
    @classmethod
    def generate_site_selection_id(cls):
        """Generate a unique site selection ID"""
        return f"KP-{uuid.uuid4().hex[:8].upper()}"


class SiteSelectionTrialInfo(Base):
    __tablename__ = "site_selection_trial_info"
    __table_args__ = (
        UniqueConstraint('site_selection_id', name='uq_site_selection_trial_info'),
        {'schema': 'site_selection'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    site_selection_id           = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=False, unique=True)

    # Trial information
    trial_title                 = Column(String(512))
    conditions                  = Column(ARRAY(String))
    background_scientific       = Column(Text)
    trial_rationale             = Column(Text)
    trial_constraints           = Column(Text)
    target_demographic          = Column(JSONB)  # Age range, gender, etc.

    # Additional trial metadata
    primary_indication          = Column(String(255))
    study_phase                 = Column(String(50))  # Phase I, II, III, IV
    study_type                  = Column(String(100))  # Interventional, Observational
    intervention_model          = Column(String(100))  # Parallel, Crossover, Single Group
    primary_purpose             = Column(String(255))  # Treatment, Prevention, Diagnostic
    study_design                = Column(JSONB, default={})  # Study design (e.g., Randomized, Observational)

    # Relationships
    site_selections             = relationship("MySiteSelection", back_populates="site_trial_info", passive_deletes=True)

class SiteSelectionTeamMember(Base):
    __tablename__ = "site_selection_team_members"
    __table_args__ = (
        UniqueConstraint('site_selection_id', 'user_id', name='uq_site_selection_team_member'),
        {'schema': 'site_selection'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_selection_id   = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=False)
    user_id             = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    role                = Column(String(100), nullable=False)
    
    # Permissions
    can_edit            = Column(Boolean, nullable=False, default=False)
    can_manage_team     = Column(Boolean, nullable=False, default=False)

    # Relationships
    site_selection      = relationship("MySiteSelection", back_populates="team_members", passive_deletes=True)
    user                = relationship("User", back_populates="site_selection_team_members", passive_deletes=True)


class MySiteSelectionSites(Base):
    __tablename__ = "my_site_selection_sites"
    __table_args__ = (
        UniqueConstraint('site_selection_id', 'site_id', name='uq_site_selection_sites'),
        {'schema': 'site_selection'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    site_selection_id           = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=False)
    site_id                     = Column(BigInteger, ForeignKey('sites.sites.id', ondelete="CASCADE"), nullable=False)

    status                      = Column(Enum(SiteStatus, values_callable=lambda x: [e.value for e in x], schema='site_selection'), nullable=False, default=SiteStatus.SHORTLISTED)
    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(Text)

    # Relationships
    site_selections             = relationship("MySiteSelection", back_populates="site_selection_sites", passive_deletes=True)
    site                        = relationship("KitsaSite", back_populates="site_selection_sites", passive_deletes=True)
    site_selection_activities   = relationship("SiteSelectionActivity", back_populates="site_selection_site", cascade="all, delete-orphan", passive_deletes=True)


# class SiteAgentResults(Base):
#     __tablename__ = "site_agent_results"
#     __table_args__ = (
#         UniqueConstraint("site_selection_id", "conversation_id", "site_id", name='uq_site_agent_results'),
#         {'schema': 'site_selection'}
#     )

#     id                          = Column(BigInteger, primary_key=True, autoincrement=True)
#     site_selection_id           = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=False)
#     conversation_id             = Column(BigInteger, ForeignKey("protocol.conversations.id", ondelete="CASCADE"), nullable=False)
#     site_id                     = Column(BigInteger, ForeignKey('sites.sites.id', ondelete="CASCADE"), nullable=False)

#     # Relationships
#     site_selections             = relationship("MySiteSelection", back_populates="site_agent_result", passive_deletes=True)
#     conversation                = relationship("Conversation", back_populates="site_agent_result", passive_deletes=True)
#     site                        = relationship("KitsaSite", back_populates="site_agent_result", passive_deletes=True)


# Models for Site Feasibility Activities and Documents
class SiteSelectionActivity(Base):
    __tablename__ = "site_selection_activities"
    __table_args__ = (
        {'schema': 'site_selection'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    site_selection_site_id      = Column(BigInteger, ForeignKey('site_selection.my_site_selection_sites.id', ondelete="CASCADE"), nullable=False)

    # Activity details
    activity_type               = Column(String(100), nullable=False)
    activity_detail             = Column(String(512))
    activity_info               = Column(JSONB, default={})  # Additional structured info about the activity

    # Priority and tags
    priority                    = Column(Enum(PriorityType, values_callable=lambda x: [e.value for e in x], schema='site_selection'), default=PriorityType.MEDIUM)

    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(Text)

    # Relationships
    site_selection_site        = relationship("MySiteSelectionSites", back_populates="site_selection_activities", passive_deletes=True)
    documents                  = relationship("SiteSelectionActivityDocument", back_populates="activity", cascade="all, delete-orphan", passive_deletes=True)


class SiteSelectionActivityDocument(Base):
    __tablename__ = "site_selection_activity_documents"
    __table_args__ = (
        {'schema': 'site_selection'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    activity_id             = Column(BigInteger, ForeignKey('site_selection.site_selection_activities.id', ondelete="CASCADE"), nullable=False)
    
    # Document information
    document_type           = Column(String(255), nullable=False)
    file_name               = Column(String(255), nullable=False)
    file_path               = Column(String(512), nullable=False)  # S3 path or similar
    file_size               = Column(BigInteger)
    mime_type               = Column(String(100))

    # Metadata
    description             = Column(Text)
    
    # Relationship
    activity                = relationship("SiteSelectionActivity", back_populates="documents", passive_deletes=True)


class SiteSelectionDocument(Base):
    __tablename__ = "site_selection_documents"
    __table_args__ = (
        {'schema': 'site_selection'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_selection_id       = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=False)
    
    # Document information
    title                   = Column(String(255), nullable=False)
    version_number          = Column(Float, nullable=False)
    document_type           = Column(String(255), nullable=False)
    file_name               = Column(String(255), nullable=False)
    file_path               = Column(String(512), nullable=False)  # S3 path or similar
    file_size               = Column(BigInteger)
    mime_type               = Column(String(100))

    # Metadata
    description             = Column(Text)
    
    # Relationships
    site_selections         = relationship("MySiteSelection", back_populates="documents", passive_deletes=True)



