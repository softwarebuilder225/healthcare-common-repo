from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Float, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.sql import text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
import uuid

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.my_trials.site_selection.enum import SiteStatus, PriorityType





class MySiteTeamMember(Base):
    """Model for storing team members at a site with their roles and qualifications.
    Scoped to a site only — shared across all trials that include this site.
    Visibility is controlled via MySiteTeamMemberAssociations.
    """
    __tablename__ = 'my_site_team_members'
    __table_args__ = (
        {'schema': 'site_selection'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id                 = Column(BigInteger, nullable=False)
    
    # Personal Information
    first_name              = Column(String(100), nullable=False)
    last_name               = Column(String(100), nullable=False)
    middle_name             = Column(String(100))
    title                   = Column(String(255))  # Dr., Prof., etc.
    email                   = Column(String(255))
    phone                   = Column(String(50))
    mobile_phone            = Column(String(50))
    
    # Role and Status
    department              = Column(String(255))
    role                    = Column(String(100), nullable=False)
    job_title               = Column(String(255))
    is_active               = Column(Boolean, default=True)
    
    credentials             = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))  # MD, PhD, RN, etc.
    qualifications          = Column(JSONB, server_default=text("'{}'::jsonb"))  # Flexible field for additional qualifications
    social_profiles        = Column(JSONB, server_default=text("'{}'::jsonb"))  # LinkedIn, ResearchGate, etc.

    # CV and Documents
    cv_url                  = Column(String(512))  # URL to CV document
    cv_filename             = Column(String(255))  # Original filename
    cv_info                 = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))  
    
    # Additional metadata
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))  # Tags for skills, expertise, etc.    
    notes                   = Column(Text)  # Internal notes
    external_references     = Column(JSONB, server_default=text("'{}'::jsonb"))  # Links to external profiles (LinkedIn, etc.)
    
    
    # Relationship
    associations            = relationship("MySiteTeamMemberAssociation", back_populates="team_member", cascade="all, delete-orphan", passive_deletes=True)
    
    @property
    def full_name(self):
        """Return the full name of the team member"""
        parts = [self.first_name]
        if self.middle_name:
            parts.append(self.middle_name)
        parts.append(self.last_name)
        return ' '.join(parts)
    
    @property
    def display_name(self):
        """Return display name with title if available"""
        name = self.full_name
        if self.title:
            return f"{self.title} {name}"
        return name
    
    def __repr__(self):
        return f"<SiteTeamMember(id={self.id}, name='{self.full_name}', role='{self.role.value}', site_id={self.site_id})>"


class MySiteTeamMemberAssociation(Base):
    """Links a site team member to a specific trial module.
    A contact at a site is only visible to users who have access to the trial/module
    that created the association. When the same site is added to a new trial, the
    trial owner can choose to associate existing contacts with the new trial.
    """
    __tablename__ = 'my_site_team_member_associations'
    __table_args__ = (
        UniqueConstraint('my_site_team_member_id', 'trial_id', 'module_id', name='uq_site_team_member_association'),
        {'schema': 'site_selection'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    my_site_team_member_id      = Column(BigInteger, ForeignKey('site_selection.my_site_team_members.id', ondelete='CASCADE'), nullable=False)
    trial_id                    = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete='CASCADE'), nullable=False)
    module_id                   = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete='CASCADE'), nullable=False)

    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                       = Column(Text)

    # Relationships
    team_member         = relationship("MySiteTeamMember", back_populates="associations", passive_deletes=True)
    module              = relationship("MyTrialModule", back_populates="site_team_member_associations", passive_deletes=True)




class MySiteSelectionSites(Base):
    __tablename__ = "my_site_selection_sites"
    __table_args__ = (
        UniqueConstraint('trial_id', 'module_id', 'site_id', name='uq_site_selection_sites'),
        {'schema': 'site_selection'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                    = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete='CASCADE'), nullable=False)
    module_id                   = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete='CASCADE'), nullable=False)
    site_id                     = Column(BigInteger, nullable=False)

    status                      = Column(Enum(SiteStatus, values_callable=lambda x: [e.value for e in x], schema='site_selection'), nullable=False, default=SiteStatus.SHORTLISTED)
    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes                       = Column(Text)

    # Relationships
    module                      = relationship("MyTrialModule", back_populates="site_selection_sites", passive_deletes=True)
    site_selection_activities   = relationship("SiteSelectionActivity", back_populates="site_selection_site", cascade="all, delete-orphan", passive_deletes=True)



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
    activity_detail             = Column(Text)
    activity_info               = Column(JSONB, default={})  # Additional structured info about the activity

    # Priority and tags
    priority                    = Column(Enum(PriorityType, values_callable=lambda x: [e.value for e in x], schema='site_selection'), default=PriorityType.MEDIUM)

    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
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
    trial_id                = Column(BigInteger, ForeignKey('my_trials.my_trials.id', ondelete='CASCADE'), nullable=False)
    module_id               = Column(BigInteger, ForeignKey('my_trials.my_trial_modules.id', ondelete='CASCADE'), nullable=False)
    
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
    module                  = relationship("MyTrialModule", back_populates="site_selection_documents", passive_deletes=True)