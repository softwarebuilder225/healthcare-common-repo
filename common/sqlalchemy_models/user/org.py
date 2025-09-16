from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Date, Table, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base

# -------------------------------------------------------------------------
# Imports for FKs and relationships
# -------------------------------------------------------------------------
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
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    org_uq_id   = Column(String(255), nullable=False)
    org_type    = Column(Enum(OrgType, values_callable=lambda x: [e.value for e in x], schema='users'), nullable=False)
    name        = Column(String(255), nullable=False)
    description = Column(Text)
    website     = Column(String(512))
    logo_url    = Column(String(512))

    profile_photo_original_url   = Column(String(512))
    profile_photo_thumbnail_url  = Column(String(512))
    profile_photo_medium_url     = Column(String(512))    
    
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
    members             = relationship("OrganizationMember", back_populates="organization")
    site_associations   = relationship("OrganizationSiteAssociation", back_populates="organization")   
    app_access          = relationship("OrgAppAccess", back_populates="organization")
    layer_accesses      = relationship("GroupOrgAccess", back_populates="organization")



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
    organization    = relationship("Organization", back_populates="members")
    user            = relationship("User", back_populates="organizations")


