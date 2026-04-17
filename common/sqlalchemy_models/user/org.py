from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Date, Table, Enum, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.sql import func, text
from datetime import datetime, timezone
import uuid
import enum

from common.sqlalchemy_models.base_class import Base

# -------------------------------------------------------------------------
# Imports for FKs and relationships
# -------------------------------------------------------------------------
# Import MediaType at package level to avoid circular imports
from common.sqlalchemy_models.sites import MediaType
# -------------------------------------------------------------------------


# Enums for user types and preferences
class OrgType(enum.Enum):
    SPONSOR     = "sponsor"
    SITE        = "site"
    CRO         = "cro"
    SMO         = "smo"
    PROVIDER    = "provider"
    KITSA       = "kitsa"


class OrganizationRoleType(enum.Enum):
    SUPERADMIN = "superadmin"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


# Organization model
class Organization(Base):
    """Organization model"""
    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint('org_uq_id', name='uq_users_orgs'),
        UniqueConstraint('profile_id', name='uq_users_orgs_profile_id'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    org_uq_id   = Column(String(255), nullable=False)
    profile_id  = Column(String(255), nullable=False)
    org_type    = Column(Enum(OrgType, values_callable=lambda x: [e.value for e in x], schema='users'), nullable=False)
    name        = Column(String(255), nullable=False)
    description = Column(Text)
    logo_url    = Column(String(512))
    is_profile_visible = Column(Boolean, default=False)

    profile_photo_original_url   = Column(String(512))
    profile_photo_thumbnail_url  = Column(String(512))
    profile_photo_medium_url     = Column(String(512))
    qr_code_url                  = Column(String(512))
    
    # Additional organization data
    address1    = Column(String(255))
    address2    = Column(String(255))
    city        = Column(String(100))
    state       = Column(String(100))
    postal_code = Column(String(20))
    country     = Column(String(100))
    latitude    = Column(Numeric(10, 6))
    longitude   = Column(Numeric(10, 6))
    
    # Relationships
    members             = relationship("OrganizationMember", back_populates="organization")
    site_associations   = relationship("OrganizationSiteAssociation", back_populates="organization")   
    app_access          = relationship("OrgAppAccess", back_populates="organization")
    layer_accesses      = relationship("GroupOrgAccess", back_populates="organization")
    
    # New relationships - equivalent to Site model
    contact             = relationship("OrganizationContact", back_populates="organization", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    media               = relationship("OrganizationMedia", back_populates="organization", cascade="all, delete-orphan", passive_deletes=True)
    team_members        = relationship("OrganizationTeamMember", back_populates="organization", cascade="all, delete-orphan", passive_deletes=True)
    
    # Data registry relationships
    answer_registry_data = relationship("OrgDataAnswerRegistry", back_populates="organization", cascade="all, delete-orphan", passive_deletes=True)
    public_source_data   = relationship("OrgDataPublicSource", back_populates="organization", cascade="all, delete-orphan", passive_deletes=True)

    @classmethod
    def generate_org_uq_id(cls):
        """Generate a unique organization ID"""
        return f"ko-{uuid.uuid4().hex[:8]}"



# New table for users in organizations with roles and permissions
class OrganizationMember(Base):
    """Organization Member model with roles and permissions"""
    __tablename__       = "organization_members"
    __table_args__      = (
        UniqueConstraint('org_id', 'user_id', name='uq_users_org_members'),
        {'schema': 'users'}
    )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    user_id         = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)

    # Role and permissions
    role            = Column(Enum(OrganizationRoleType, values_callable=lambda x: [e.value for e in x], schema='users'), nullable=False, default="member")
    permissions     = Column(JSONB, default={})
    is_active       = Column(Boolean, default=False, nullable=False)
    is_public       = Column(Boolean, default=False, nullable=False)  # visible on user public profile
    
    
    # Relationships - use string references instead of imported classes
    organization    = relationship("Organization", back_populates="members")
    user            = relationship("User", back_populates="organizations")


class AdminActiveOrg(Base):
    """
    Stores the currently 'visited' org for Kitsa admins/superadmins.
    Kitsa admins can switch to any org without creating a real OrganizationMember entry.
    When a row exists here, auth token auto-fetch uses this org instead of OrganizationMember.is_active.
    Deleting the row means the admin has no active org.
    """
    __tablename__ = "admin_active_org"
    __table_args__ = (
        UniqueConstraint('user_id', name='uq_users_admin_active_org_user'),
        {'schema': 'users'}
    )

    id         = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id    = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    org_id     = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    user         = relationship("User", foreign_keys=[user_id])
    organization = relationship("Organization", foreign_keys=[org_id])


class OrganizationContact(Base):
    """Organization Contact model - equivalent to KitsaSiteContact"""
    __tablename__ = 'organization_contact'
    __table_args__ = (
        UniqueConstraint('org_id', name='uq_users_organization_contact'),
        {'schema': 'users'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    website_url             = Column(String(512))
    phone                   = Column(String(50))
    email                   = Column(String(255))
    primary_contact_info    = Column(JSONB, server_default=text("'{}'::jsonb"))
    secondary_contact_info  = Column(JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationship
    organization = relationship("Organization", back_populates="contact", passive_deletes=True)


class OrganizationMedia(Base):
    """Organization Media model - equivalent to SiteMedia"""
    __tablename__ = 'organization_media'
    __table_args__ = (
        UniqueConstraint('org_id', 'media_type', 'url', name='uq_users_organization_media'),
        {'schema': 'users'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id              = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    media_type          = Column(Enum(MediaType, values_callable=lambda x: [e.value for e in x], schema='users'), nullable=False)
    media_order         = Column(Integer)
    title               = Column(String(255))
    description         = Column(Text)
    url                 = Column(String(512), nullable=False)
    thumbnail_url       = Column(String(512))
    medium_url          = Column(String(512))
    source              = Column(String(255))
    source_url          = Column(String(512))
    latitude            = Column(Numeric(10, 6))
    longitude           = Column(Numeric(10, 6))
    source_timestamp    = Column(DateTime(timezone=True), default=func.now())
    is_primary          = Column(Boolean, default=False)
    is_active           = Column(Boolean, default=True)
    source_reference    = Column(String(255))
    file_metadata       = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)
    
    # Relationship
    organization = relationship("Organization", back_populates="media", passive_deletes=True)


class OrganizationTeamMember(Base):
    """Organization Team Member model - equivalent to SiteTeamMember"""
    __tablename__ = 'organization_team_members'
    __table_args__ = (
        {'schema': 'users'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    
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
    
    credentials             = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)  # MD, PhD, RN, etc.
    qualifications          = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)  # Flexible field for additional qualifications
    social_profiles         = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)  # LinkedIn, ResearchGate, etc.

    # CV and Documents
    cv_url                  = Column(String(512))  # URL to CV document
    cv_filename             = Column(String(255))  # Original filename
    cv_info                 = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)  
    
    # Additional metadata
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)  # Tags for skills, expertise, etc.    
    notes                   = Column(Text)  # Internal notes
    external_references     = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)  # Links to external profiles (LinkedIn, etc.)
    
    # Relationship
    organization = relationship("Organization", back_populates="team_members", passive_deletes=True)
    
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
        return f"<OrganizationTeamMember(id={self.id}, name='{self.full_name}', role='{self.role}', org_id={self.org_id})>"