from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Date, Table,Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base


# Enums for user types and preferences
class OrgType(enum.Enum):
    SPONSOR     = "sponsor"
    SITE        = "site"
    CRO         = "cro"
    SMO         = "smo"
    PROVIDER    = "provider"
    KITSA       = "kitsa"


class OrganizationRoleType(enum.Enum):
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
    org_type    = Column(Enum(OrgType, schema='users'), nullable=False)
    name        = Column(String(255), nullable=False)
    type        = Column(String(50)) 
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
    members                 = relationship("OrganizationMember"         , back_populates="organization")
    parent_relationships    = relationship("OrganizationRelationship"   , foreign_keys="OrganizationRelationship.child_id", back_populates="child")
    child_relationships     = relationship("OrganizationRelationship"   , foreign_keys="OrganizationRelationship.parent_id", back_populates="parent")


# New table for parent-child relationships between organizations
class OrganizationRelationship(Base):
    """Organization Relationship model for parent-child hierarchy"""
    __tablename__ = "organization_relationships"
    __table_args__ = ( UniqueConstraint('parent_id', 'child_id', name='uq_users_orgs_relationships'),
                    {'schema': 'users'}
                    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    parent_id           = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    child_id            = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False, index=True)

    relationship_type   = Column(String(50), default="smo")
       
    # Relationships
    parent              = relationship("Organization", foreign_keys=[parent_id], back_populates="child_relationships")
    child               = relationship("Organization", foreign_keys=[child_id], back_populates="parent_relationships")


# New table for users in organizations with roles and permissions
class OrganizationMember(Base):
    """Organization Member model with roles and permissions"""
    __tablename__       = "organization_members"
    __table_args__      = ( UniqueConstraint('org_id', 'user_id', name='uq_users_org_members'),
                        {'schema': 'users'}
                           )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(BigInteger, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id         = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False, index=True)

    # Role and permissions
    role            = Column(Enum(OrganizationRoleType, schema='users'), nullable=False, default="member")
    permissions     = Column(JSONB, default={})
    is_primary      = Column(Boolean, default=False)  # Whether this is the user's primary organization
    
    
    # Relationships
    organization = relationship("Organization", back_populates="members")
    user = relationship("User", back_populates="organizations")

