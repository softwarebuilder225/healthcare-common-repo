from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, Float
from sqlalchemy.sql import text
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.sql import func
from datetime import datetime, timezone
import uuid
import enum

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.sites.enums   import OrganizationType, MediaType

# -------------------------------------------------------------------------
# Imports for FKs and relationships
# -------------------------------------------------------------------------

from common.sqlalchemy_models.sites.metrics                 import SiteStatistics
from common.sqlalchemy_models.sites.helpers                 import SiteConditions, SiteSponsors, FeaturedSite
from common.sqlalchemy_models.sites.site_data               import SiteDataPublicSource, SiteDataGoogleMaps, SiteDataCtGovTrials, SiteDataAnswerRegistry


class KitsaSite(Base):
    __tablename__ = "sites"
    __table_args__ = (
        UniqueConstraint('profile_id'   , name='uq_sites_profile_id'),
        UniqueConstraint('kitsa_id'     , name='uq_sites_kitsa_id'),
        {'schema': 'sites'}
    )
    
    id                              = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id                        = Column(String(16), nullable=False)
    profile_id                      = Column(String(255), nullable=False)
    organization_type               = Column(Enum(OrganizationType, schema='sites'))
    is_verified                     = Column(Boolean, default=False)
    is_active                       = Column(Boolean, default=True)
    is_ehr_connected                = Column(Boolean, default=False)
    is_parent                       = Column(Boolean, default=False)
    profile_completion              = Column(Float, default=0.0)

    profile_photo_original_url      = Column(String(512))
    profile_photo_thumbnail_url     = Column(String(512))
    profile_photo_medium_url        = Column(String(512))
    qr_code_url                     = Column(String(512))

    site_tags                       = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))

    # CORRECTED RELATIONSHIPS with proper cascade configuration
    contact                 = relationship("KitsaSiteContact", back_populates="site", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    locations               = relationship("KitsaSiteNameLocation", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    ctgov_mappings          = relationship("KitsaCtGovSiteMapping", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    media                   = relationship("SiteMedia", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)


    # Metrics
    statistics              = relationship("SiteStatistics", back_populates="site", uselist=False, cascade="all, delete-orphan", passive_deletes=True)

    # Helpers
    site_conditions         = relationship("SiteConditions", back_populates="site", cascade="all, delete-orphan", passive_deletes=True) 
    site_sponsors           = relationship("SiteSponsors", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)   
    featured_listings       = relationship("FeaturedSite", back_populates="site", uselist=False, cascade="all, delete-orphan", passive_deletes=True)

    # Site Organization Association
    organization_associations = relationship("OrganizationSiteAssociation", back_populates="site")

    # Claim/Register Sites
    claim_site                = relationship("ClaimSiteRequest", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    register_site             = relationship("RegisterSiteRequest", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)

    # Public Sources
    public_source_data      = relationship("SiteDataPublicSource", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    ctgov_data              = relationship("SiteDataCtGovTrials", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    answer_registry_data    = relationship("SiteDataAnswerRegistry", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    
    # Relationships with Site Selection
    site_selection_sites    = relationship("MySiteSelectionSites", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    
    # Team Members
    team_members                = relationship("SiteTeamMember", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    site_selection_team_members = relationship("MySiteTeamMember", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)



    @classmethod
    def generate_kitsa_id(cls):
        """Generate a unique KitsaID for a new site"""
        return f"ks-{uuid.uuid4().hex[:8]}"


class KitsaSiteContact(Base):
    __tablename__ = 'site_contact'
    __table_args__ = (
        UniqueConstraint('site_id', name='uq_sites_site_contact'),
        {'schema': 'sites'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id                 = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    website_url             = Column(String(512))
    phone                   = Column(String(50))
    email                   = Column(String(255))
    primary_contact_info    = Column(JSONB, server_default=text("'{}'::jsonb"))
    secondary_contact_info  = Column(JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationship
    site = relationship("KitsaSite", back_populates="contact", passive_deletes=True)


class KitsaSiteNameLocation(Base):
    __tablename__ = 'site_locations'
    __table_args__ = (
        UniqueConstraint('site_id', name='uq_sites_site_locations', 
                        deferrable=True, initially='DEFERRED'),
        {'schema': 'sites'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    name                = Column(String(255), nullable=False)
    alternate_name      = Column(String(255))
    address             = Column(String(255))
    address2            = Column(String(255))
    city                = Column(String(100))
    state               = Column(String(100))
    zip                 = Column(String(100))
    country             = Column(String(100))
    latitude            = Column(Numeric(10, 6))
    longitude           = Column(Numeric(10, 6))
    google_place_id     = Column(String(100))

    # Relationship - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="locations", passive_deletes=True)


class KitsaCtGovSiteMapping(Base):
    __tablename__ = 'ctgov_site_mappings'
    __table_args__ = (
        UniqueConstraint('site_id', 'ctgov_facility_id', name='uq_ctgov_site_mapping'),
        UniqueConstraint('ctgov_facility_id'           , name='uq_ctgov_site_mapping_ctgov_facility_id'),
        {'schema': 'sites'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    ctgov_facility_id   = Column(Integer, nullable=False)
    confidence_score    = Column(Numeric(5, 2), default=100.0)
    
    # Relationship
    site = relationship("KitsaSite", back_populates="ctgov_mappings")



class SiteMedia(Base):
    __tablename__ = 'site_media'
    __table_args__ = (
        UniqueConstraint('site_id', 'media_type', 'url', name='uq_sites_site_media'),
        {'schema': 'sites'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    media_type          = Column(Enum(MediaType, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)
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
    file_metadata       = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    
    # Relationship
    site                = relationship("KitsaSite", back_populates="media")



class OrganizationSiteAssociation(Base):
    """Association model for Organization-Site relationships with additional metadata"""
    __tablename__ = 'organization_site_association'
    __table_args__ = (
        UniqueConstraint('org_id', 'site_id', name='uq_organization_site_association'),
        {'schema': 'sites'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id      = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    site_id     = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)

    tags        = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    notes       = Column(Text, nullable=True)

    
    # Relationships
    organization = relationship("Organization", back_populates="site_associations")
    site = relationship("KitsaSite", back_populates="organization_associations")


class SiteTeamMember(Base):
    """Model for storing team members at a site with their roles and qualifications"""
    __tablename__ = 'site_team_members'
    __table_args__ = (
        {'schema': 'sites'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id                 = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    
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
    site = relationship("KitsaSite", back_populates="team_members", passive_deletes=True)
    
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
