from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Date, Table, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base

# -------------------------------------------------------------------------
# Imports for FKs and relationships
# -------------------------------------------------------------------------
from common.sqlalchemy_models.sites.site   import KitsaSite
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


# Association table for organization saved site tags
org_saved_site_tag_association = Table(
    'org_saved_site_tag_association', 
    Base.metadata,
    Column('saved_site_id', BigInteger, ForeignKey('users.org_saved_sites.id', ondelete="CASCADE"), primary_key=True),
    Column('tag_id', BigInteger, ForeignKey('users.org_saved_site_tags.id', ondelete="CASCADE"), primary_key=True),
    schema='users'
)


# Organization model
class Organization(Base):
    """Organization model"""
    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint('org_uq_id', name='uq_users_orgs'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    org_uq_id   = Column(String(255), nullable=False)
    org_type    = Column(Enum(OrgType, values_callable=lambda x: [e.value for e in x], schema='users'), nullable=False)
    name        = Column(String(255), nullable=False)
    description = Column(Text)
    website     = Column(String(512))
    logo_url    = Column(String(512))
    
    # Additional organization data
    address1    = Column(String(255))
    address2    = Column(String(255))
    city        = Column(String(100))
    state       = Column(String(100))
    postal_code = Column(String(20))
    country     = Column(String(100))
    phone       = Column(String(50))
    email       = Column(String(255))
    
    # Relationships
    members                 = relationship("OrganizationMember", back_populates="organization")
    parent_relationships    = relationship("OrganizationRelationship", foreign_keys="OrganizationRelationship.child_id", back_populates="child")
    child_relationships     = relationship("OrganizationRelationship", foreign_keys="OrganizationRelationship.parent_id", back_populates="parent")
    
    # Organization-level saved sites functionality
    saved_sites             = relationship("OrgSavedSite", back_populates="organization")
    saved_site_groups       = relationship("OrgSavedSiteGroup", back_populates="organization")
    saved_site_tags         = relationship("OrgSavedSiteTag", back_populates="organization")

    site_associations = relationship("OrganizationSiteAssociation", back_populates="organization")


# New table for parent-child relationships between organizations
class OrganizationRelationship(Base):
    """Organization Relationship model for parent-child hierarchy"""
    __tablename__ = "organization_relationships"
    __table_args__ = (
        UniqueConstraint('parent_id', 'child_id', name='uq_users_orgs_relationships'),
        {'schema': 'users'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    parent_id           = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    child_id            = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)

    relationship_type   = Column(String(50), default="smo")
       
    # Relationships
    parent              = relationship("Organization", foreign_keys=[parent_id], back_populates="child_relationships")
    child               = relationship("Organization", foreign_keys=[child_id], back_populates="parent_relationships")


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
    is_active       = Column(Boolean, default=False)
    
    
    # Relationships - use string references instead of imported classes
    organization = relationship("Organization", back_populates="members")
    user = relationship("User", back_populates="organizations")


# Organization-level saved site groups
class OrgSavedSiteGroup(Base):
    """Groups for organizing saved sites at organization level"""
    __tablename__ = "org_saved_site_groups"
    __table_args__ = (
        UniqueConstraint('org_id', 'name', name='uq_users_org_saved_site_groups_name'),
        {'schema': 'users'}
    )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    name            = Column(String(255), nullable=False)
    description     = Column(Text, nullable=True)
    
    # Relationships
    organization    = relationship("Organization", back_populates="saved_site_groups")
    saved_sites     = relationship("OrgSavedSite", back_populates="group")


# Organization-level saved site tags
class OrgSavedSiteTag(Base):
    """Tags for saved sites at organization level"""
    __tablename__ = "org_saved_site_tags"
    __table_args__ = (
        UniqueConstraint('org_id', 'name', name='uq_users_org_saved_site_tags_name'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id      = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    name        = Column(String(100), nullable=False)
    color       = Column(String(50), nullable=True)  # Optional color for UI display
    
    # Relationships
    organization = relationship("Organization", back_populates="saved_site_tags")
    saved_sites  = relationship("OrgSavedSite", secondary=org_saved_site_tag_association, back_populates="tags")


# Organization-level saved sites
class OrgSavedSite(Base):
    """Sites saved at organization level"""
    __tablename__ = "org_saved_sites"
    __table_args__ = (
        UniqueConstraint('org_id', 'site_id', name='uq_users_org_saved_sites_site'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id      = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    site_id     = Column(BigInteger, ForeignKey("sites.sites.id", ondelete="CASCADE"), nullable=False)
    group_id    = Column(BigInteger, ForeignKey("users.org_saved_site_groups.id", ondelete="SET NULL"), nullable=True)
    notes       = Column(Text, nullable=True)
    is_featured = Column(Boolean, default=False)
    
    # Relationships
    organization = relationship("Organization", back_populates="saved_sites")
    site         = relationship("KitsaSite")
    group        = relationship("OrgSavedSiteGroup", back_populates="saved_sites")
    tags         = relationship("OrgSavedSiteTag", secondary=org_saved_site_tag_association, back_populates="saved_sites")

