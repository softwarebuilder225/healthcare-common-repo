from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import uuid
import enum

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.sites.enums   import OrganizationType, DataSource, MediaType, SiteStatus, SiteRelationshipType

# -------------------------------------------------------------------------
# Imports for FKs and relationships
# -------------------------------------------------------------------------

from common.sqlalchemy_models.sites.forms                   import SiteSubmittedForm
from common.sqlalchemy_models.sites.metrics                 import SiteStatistics, SiteMetricValue, SiteStatisticsSnapshot, SiteComplianceRecord
from common.sqlalchemy_models.sites.helpers                 import SiteConditions, SiteSponsors, FeaturedSite
from common.sqlalchemy_models.manage.claim_register_site    import ClaimSiteRequest


class KitsaSite(Base):
    __tablename__ = "sites"
    __table_args__ = (
        UniqueConstraint('profile_id'   , name='uq_sites_profile_id'),
        UniqueConstraint('kitsa_id'     , name='uq_sites_kitsa_id'),
        {'schema': 'sites'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id            = Column(String(16), nullable=False)
    profile_id          = Column(String(255), nullable=False)
    website_url         = Column(String(512))
    phone               = Column(String(50))
    email               = Column(String(255))
    organization_type   = Column(Enum(OrganizationType, schema='sites'))
    organization_id     = Column(BigInteger, ForeignKey('sites.site_organizations.id'))

    
    # CORRECTED RELATIONSHIPS with proper cascade configuration
    locations               = relationship("KitsaSiteNameLocation", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    ctgov_mappings          = relationship("KitsaCtGovSiteMapping", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    capabilities            = relationship("SiteCapability", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    staff_members           = relationship("SiteStaffMember", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    scraped_data            = relationship("SiteScrapedData", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    media                   = relationship("SiteMedia", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    therapeutic_areas       = relationship("SiteTherapeuticArea", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)

    # Sites - Organizations ( SMOs, CROs, etc. ) - This is NOT User ORG
    organization            = relationship("SiteOrganization", foreign_keys=[organization_id], back_populates="sites")
    outgoing_relationships  = relationship("SiteRelationship", foreign_keys="SiteRelationship.source_site_id", back_populates="source_site", cascade="all, delete-orphan", passive_deletes=True)
    incoming_relationships  = relationship("SiteRelationship", foreign_keys="SiteRelationship.target_site_id", back_populates="target_site", cascade="all, delete-orphan", passive_deletes=True)
    operational_info        = relationship("SiteOperationalInfo", back_populates="site", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    managing_organizations  = relationship("SiteOrganizationManagement", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)

    # Forms
    submitted_forms         = relationship("SiteSubmittedForm", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)

    # Metrics
    statistics              = relationship("SiteStatistics", back_populates="site", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    metrics                 = relationship("SiteMetricValue", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    statistics_snapshots    = relationship("SiteStatisticsSnapshot", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)
    compliance              = relationship("SiteComplianceRecord", back_populates="site", uselist=False, cascade="all, delete-orphan", passive_deletes=True)

    # Helpers
    site_conditions         = relationship("SiteConditions", back_populates="site", cascade="all, delete-orphan", passive_deletes=True) 
    site_sponsors           = relationship("SiteSponsors", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)   
    featured_listings       = relationship("FeaturedSite", back_populates="site", uselist=False, cascade="all, delete-orphan", passive_deletes=True)

    # Claim Sites
    claim_site              = relationship("ClaimSiteRequest", back_populates="site", cascade="all, delete-orphan", passive_deletes=True)

    organization_associations = relationship("OrganizationSiteAssociation", back_populates="site")

    @classmethod
    def generate_kitsa_id(cls):
        """Generate a unique KitsaID for a new site"""
        return f"KS-{uuid.uuid4().hex[:8].upper()}"


class KitsaSiteNameLocation(Base):
    __tablename__ = 'site_locations'
    __table_args__ = (
        UniqueConstraint('site_id', 'name', name='uq_sites_site_locations', 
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
    is_primary          = Column(Boolean, default=False)
    phone               = Column(String(50))
    email               = Column(String(255))
    hours_of_operation  = Column(JSONB)  # Store as JSON: {"monday": "9am-5pm", "tuesday": "9am-5pm", etc.}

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





class SiteCapability(Base):
    __tablename__ = 'site_capabilities'
    __table_args__ = (
        UniqueConstraint('site_id', 'category', 'name', name='uq_sites_site_capabilities'),
        {'schema': 'sites'}
    )


    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    category            = Column(String(100), nullable=False)  # e.g., "equipment", "specialty", "certification"
    name                = Column(String(255), nullable=False)
    description         = Column(Text)
    details             = Column(JSONB)  # Additional structured details specific to capability
    source              = Column(Enum(DataSource, schema='sites'), nullable=False)
    source_reference    = Column(String(255))  # Reference to form submission ID, scrape batch ID, etc.
    
    # Relationship
    site = relationship("KitsaSite", back_populates="capabilities")


class SiteStaffMember(Base):
    __tablename__ = 'site_staff_members'
    __table_args__ = (
        UniqueConstraint('site_id', 'name', 'external_id', name='uq_sites_site_staff_members'),
        {'schema': 'sites'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    name                = Column(String(255), nullable=False)
    external_id         = Column(String(255))
    title               = Column(String(255))
    role                = Column(String(100))
    credentials         = Column(ARRAY(String))
    specialties         = Column(ARRAY(String))
    bio                 = Column(Text)
    email               = Column(String(255))
    phone               = Column(String(50))
    photo_url           = Column(String(255))
    social_links        = Column(JSONB)  # {"linkedin": "url", "twitter": "url", etc.}
    source              = Column(Enum(DataSource, schema='sites'), nullable=False)
    source_reference    = Column(String(255))

    
    # Relationship
    site = relationship("KitsaSite", back_populates="staff_members")


class ScrapeJob(Base):
    __tablename__ = 'scrape_job'
    __table_args__ = {'schema': 'sites'}
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    source              = Column(String(100), nullable=False)  # google, website, linkedin, etc.
    started_at          = Column(DateTime, nullable=False)
    completed_at        = Column(DateTime)
    status              = Column(String(50), default="in_progress")
    total_sites         = Column(Integer, default=0)
    successful_sites    = Column(Integer, default=0)
    failed_sites        = Column(Integer, default=0)
    error_log           = Column(JSONB)
    
    # Relationship
    scraped_data        = relationship("SiteScrapedData", back_populates="scrape_job")


class SiteScrapedData(Base):
    __tablename__ = 'site_scraped_data'
    __table_args__ = (
        UniqueConstraint('site_id', 'job_id', 'data_type', name='uq_sites_site_scraped_data'),
        {'schema': 'sites'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    job_id              = Column(BigInteger, ForeignKey('sites.scrape_job.id'), nullable=False)
    data_type           = Column(String(100), nullable=False)  # website_info, contact_info, team_info, etc.
    data                = Column(JSONB, nullable=False)
    url_source          = Column(String(255))
    scraped_at          = Column(DateTime, nullable=False)
    confidence_score    = Column(Numeric(5, 2))
    is_processed        = Column(Boolean, default=False)
    processed_at        = Column(DateTime)
    
    # Relationships
    site                = relationship("KitsaSite", back_populates="scraped_data")
    scrape_job          = relationship("ScrapeJob", back_populates="scraped_data")





class SiteMedia(Base):
    __tablename__ = 'site_media'
    __table_args__ = (
        UniqueConstraint('site_id', 'media_type', 'url', name='uq_sites_site_media'),
        {'schema': 'sites'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    media_type          = Column(Enum(MediaType, schema='sites'), nullable=False)
    title               = Column(String(255))
    description         = Column(Text)
    url                 = Column(String(512), nullable=False)
    thumbnail_url       = Column(String(512))
    source              = Column(Enum(DataSource, schema='sites'), nullable=False)
    source_reference    = Column(String(255))
    file_metadata       = Column(JSONB)  # File size, dimensions, duration, etc.
    
    # Relationship
    site = relationship("KitsaSite", back_populates="media")



class TherapeuticArea(Base):
    __tablename__ = 'therapeutic_areas'
    __table_args__ = (
        UniqueConstraint('name', name='uq_therapeutic_area_name'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True)
    parent_id = Column(BigInteger, ForeignKey('sites.therapeutic_areas.id'))
    
    # Self-referential relationship for hierarchical structure
    parent = relationship("TherapeuticArea", remote_side=[id], backref="children")
    # Many-to-many relationship with sites
    sites = relationship("SiteTherapeuticArea", back_populates="therapeutic_area")


class SiteTherapeuticArea(Base):
    __tablename__ = 'site_therapeutic_areas'
    __table_args__ = (
        UniqueConstraint('site_id', 'therapeutic_area_id', name='uq_site_therapeutic_area'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    therapeutic_area_id = Column(BigInteger, ForeignKey('sites.therapeutic_areas.id', ondelete='CASCADE'), nullable=False)
    expertise_level = Column(String(50))  # e.g., "primary", "secondary", "tertiary"
    years_experience = Column(Integer)
    trial_count = Column(Integer)
    source = Column(Enum(DataSource, schema='sites'), nullable=False)
    source_reference = Column(String(255))
    
    # Relationships - changed from backref to back_populates
    site = relationship("KitsaSite", back_populates="therapeutic_areas")
    therapeutic_area = relationship("TherapeuticArea", back_populates="sites")





class SiteOperationalInfo(Base):
    __tablename__ = 'site_operational_info'
    __table_args__ = (
        UniqueConstraint('site_id', name='uq_site_operational_info'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False, unique=True)
    
    status = Column(Enum(SiteStatus, schema='sites'), nullable=False, default=SiteStatus.PENDING_VERIFICATION)
    status_reason = Column(Text)
    status_changed_at = Column(DateTime)
    
    # Operational capacity
    staff_count = Column(Integer)
    max_concurrent_trials = Column(Integer)
    current_trial_count = Column(Integer)
    available_capacity = Column(Integer)
    
    # Site facilities
    total_beds = Column(Integer)
    total_exam_rooms = Column(Integer)
    square_footage = Column(Integer)
    has_pharmacy = Column(Boolean)
    has_lab = Column(Boolean)
    has_imaging = Column(Boolean)
    
    # Relationship - changed from backref to back_populates
    site = relationship("KitsaSite", back_populates="operational_info", passive_deletes=True)





class SiteRelationship(Base):
    __tablename__ = 'site_relationships'
    __table_args__ = (
        UniqueConstraint('source_site_id', 'target_site_id', 'relationship_type', 
                        name='uq_site_relationship'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    source_site_id = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    target_site_id = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    relationship_type = Column(Enum(SiteRelationshipType, schema='sites'), nullable=False)
    description = Column(Text)
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    
    # Relationships - changed from backref to back_populates
    source_site = relationship("KitsaSite", foreign_keys=[source_site_id], back_populates="outgoing_relationships", passive_deletes=True)
    target_site = relationship("KitsaSite", foreign_keys=[target_site_id], back_populates="incoming_relationships", passive_deletes=True)




class SiteOrganization(Base):
    """
    Entity that represents organizations like SMOs that may manage multiple sites
    but aren't necessarily sites themselves.
    """
    __tablename__ = 'site_organizations'
    __table_args__ = (
        UniqueConstraint('organization_id', name='uq_organization_id'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    organization_id = Column(String(16), nullable=False)  # KO-12345678 (Kitsa Organization)
    name = Column(String(255), nullable=False)
    organization_type = Column(Enum(OrganizationType, schema='sites'), nullable=False)
    description = Column(Text)
    website_url = Column(String(512))
    logo_url = Column(String(512))
    founded_year = Column(Integer)
    headquarters_address = Column(String(255))
    headquarters_city = Column(String(100))
    headquarters_state = Column(String(100))
    headquarters_country = Column(String(100))
    phone = Column(String(50))
    email = Column(String(255))
    social_links = Column(JSONB)  # LinkedIn, Twitter, etc.
    
    # Relationships - sites managed by this organization
    managed_sites = relationship("SiteOrganizationManagement", back_populates="organization")
    sites = relationship("KitsaSite", foreign_keys="KitsaSite.organization_id", back_populates="organization")

    @classmethod
    def generate_organization_id(cls):
        """Generate a unique organization ID"""
        return f"KO-{uuid.uuid4().hex[:8].upper()}"


class SiteOrganizationManagement(Base):
    """
    Represents the management relationship between organizations (like SMOs) and sites
    """
    __tablename__ = 'site_organization_management'
    __table_args__ = (
        UniqueConstraint('site_id', 'organization_id', name='uq_site_organization'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    organization_id = Column(BigInteger, ForeignKey('sites.site_organizations.id', ondelete='CASCADE'), nullable=False)

    # Management details
    relationship_type = Column(Enum(SiteRelationshipType, schema='sites'), nullable=False, default=SiteRelationshipType.SMO_MANAGED)
    management_level = Column(String(50))  # full, partial, administrative_only, etc.
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    is_active = Column(Boolean, default=True)
    
    # Contract/business details
    contract_details = Column(JSONB)  # Optional details about the management agreement
    contact_person = Column(String(255))  # Primary contact at the SMO for this site
    contact_email = Column(String(255))
    contact_phone = Column(String(50))
    
    # Relationships - changed from backref to back_populates
    site = relationship("KitsaSite", back_populates="managing_organizations")
    organization = relationship("SiteOrganization", back_populates="managed_sites")


class OrganizationSiteAssociation(Base):
    """Association model for Organization-Site relationships with additional metadata"""
    __tablename__ = 'organization_site_association'
    __table_args__ = (
        UniqueConstraint('org_id', 'site_id', name='uq_organization_site_association'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)

    # Base columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="site_associations")
    site = relationship("KitsaSite", back_populates="organization_associations")
