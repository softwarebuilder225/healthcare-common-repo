from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql import text
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base

class CurationStatus(enum.Enum):
    """Types of curation actions that can be performed on sites"""
    CREATED = "CREATED"               # Default action - create as Kitsa Site
    DELETED = "DELETED"               # Delete site (preserve IDs)
    MERGED = "MERGED"                 # Merge multiple sites into one
    UPDATED = "UPDATED"               # Update existing site with new data

class CurationVerificationStatus(enum.Enum):
    """Status of curation records"""
    PENDING = "PENDING"               # Awaiting review (optional workflow)
    APPROVED = "APPROVED"             # Currently active rule
    REJECTED = "REJECTED"             # Rejected rule (not applied)

class SiteCurationTeamRole(enum.Enum):
    """Roles for site curation team members"""
    KITSA_SITE_OWNER = "KITSA_SITE_OWNER"           # Owner of the Kitsa site profile
    CURATION_TEAM_MEMBER = "CURATION_TEAM_MEMBER"   # Member of curation team

class SiteCurationMaster(Base):
    """
    Master table for ALL sites - stores the original CTGov facility data
    and current action. This is the source of truth for all sites.
    """
    __tablename__ = 'site_curation_master'
    __table_args__ = (
        # Unique constraint on the combination of facility attributes
        UniqueConstraint(
            'ctgov_name', 'ctgov_city', 'ctgov_state', 'ctgov_zip', 'ctgov_country', 'ctgov_latitude', 'ctgov_longitude',
            name='uq_site_curation_master_ctgov'
        ),
        UniqueConstraint('kitsa_id', name='uq_site_curation_master_kitsa_id'),
        {'schema': 'kitsa'}
    )
    
    # Identifier    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id            = Column(String(16), nullable=False)
    
    # Main Columns    
    ctgov_name          = Column(String(255), nullable=False)
    ctgov_city          = Column(String(100))
    ctgov_state         = Column(String(100))
    ctgov_zip           = Column(String(100))
    ctgov_country       = Column(String(100))
    ctgov_latitude      = Column(Numeric(10, 6))
    ctgov_longitude     = Column(Numeric(10, 6))



    # The current action to take
    action_type = Column(Enum(CurationStatus, schema='kitsa'), 
                        nullable=False, 
                        default=CurationStatus.CREATED)
    
    # Curation metadata
    tags       = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    notes      = Column(String       , nullable=True)
    
    # Relationships
    name_history = relationship("SiteCurationName", back_populates="curation_master")
    merge_history = relationship("SiteCurationMerge", back_populates="curation_master")  # Added
    location_history = relationship("SiteCurationLocation", back_populates="curation_master")
    coordinate_history = relationship("SiteCurationCoordinates", back_populates="curation_master")
    visibility_history = relationship("SiteCurationVisibility", back_populates="curation_master")
    team_member_history = relationship("SiteCurationTeamMember", back_populates="curation_master")


class SiteCurationName(Base):
    """
    History of name changes for sites
    """
    __tablename__ = 'site_curation_name'
    __table_args__ = (
        {'schema': 'kitsa'}
    )
    
    # Identifier    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id = Column(String(16), ForeignKey('kitsa.site_curation_master.kitsa_id'), nullable=False)
    
    # Main Columns
    name = Column(String(255), nullable=False)

    # Change Metadata
    is_current = Column(Boolean, nullable=False, default=True)
    change_reason = Column(Text)
    status = Column(Enum(CurationVerificationStatus, schema='kitsa'), 
                   nullable=False, 
                   default=CurationVerificationStatus.PENDING)

    # Relationship
    curation_master = relationship("SiteCurationMaster", back_populates="name_history")


class SiteCurationMerge(Base):
    """
    History of merge operations for sites
    """
    __tablename__ = 'site_curation_merge'
    __table_args__ = (
        {'schema': 'kitsa'}
    )
    
    # Identifier    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id = Column(String(16), ForeignKey('kitsa.site_curation_master.kitsa_id'), nullable=False)
    
    # Main Columns
    target_kitsa_id = Column(String(16), nullable=False)  # Should not be nullable

    # Change Metadata
    is_current = Column(Boolean, nullable=False, default=True)
    change_reason = Column(Text)
    status = Column(Enum(CurationVerificationStatus, schema='kitsa'), 
                   nullable=False, 
                   default=CurationVerificationStatus.PENDING)

    # Relationship
    curation_master = relationship("SiteCurationMaster", back_populates="merge_history")


class SiteCurationLocation(Base):
    """
    History of location/address changes for sites
    """
    __tablename__ = 'site_curation_location'
    __table_args__ = (
        {'schema': 'kitsa'}
    )
    
    # Identifier    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id = Column(String(16), ForeignKey('kitsa.site_curation_master.kitsa_id'), nullable=False)
    
    # Main Columns
    address = Column(String(255))
    address2 = Column(String(255))
    city = Column(String(100))
    state = Column(String(100))
    zip = Column(String(20))
    country = Column(String(100))
    
        
    # Change Metadatas
    is_current = Column(Boolean, nullable=False, default=True)
    change_reason = Column(Text)
    status = Column(Enum(CurationVerificationStatus, schema='kitsa'), 
                   nullable=False, 
                   default=CurationVerificationStatus.PENDING)
    
    # Relationship
    curation_master = relationship("SiteCurationMaster", back_populates="location_history")


class SiteCurationCoordinates(Base):
    """
    History of coordinate changes for sites
    """
    __tablename__ = 'site_curation_coordinates'
    __table_args__ = (
        {'schema': 'kitsa'}
    )
    
    # Identifier    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id = Column(String(16), ForeignKey('kitsa.site_curation_master.kitsa_id'), nullable=False)
    
    # Main Columns
    latitude = Column(Numeric(10, 6), nullable=False)
    longitude = Column(Numeric(10, 6), nullable=False)
    coordinate_source = Column(String(50))  # e.g., "manual", "geocoded", "ctgov"
    
    # Change Metadata
    is_current = Column(Boolean, nullable=False, default=True)
    change_reason = Column(Text)
    status = Column(Enum(CurationVerificationStatus, schema='kitsa'), 
                   nullable=False, 
                   default=CurationVerificationStatus.PENDING)
    
    # Relationship
    curation_master = relationship("SiteCurationMaster", back_populates="coordinate_history")


class SiteCurationVisibility(Base):
    """
    History of visibility changes (show/delete) for sites
    """
    __tablename__ = 'site_curation_visibility'
    __table_args__ = (
        {'schema': 'kitsa'}
    )

    # Identifier    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id = Column(String(16), ForeignKey('kitsa.site_curation_master.kitsa_id'), nullable=False)
    
    # Main Columns
    is_visible = Column(Boolean, nullable=False, default=True)  # True = show, False = deleted
    
    # Change Metadata
    is_current = Column(Boolean, nullable=False, default=True)
    change_reason = Column(Text)
    status = Column(Enum(CurationVerificationStatus, schema='kitsa'), 
                   nullable=False, 
                   default=CurationVerificationStatus.PENDING)
        
    # Relationship
    curation_master = relationship("SiteCurationMaster", back_populates="visibility_history")


class SiteCurationTeamMember(Base):
    """
    Team members assigned to work on a site curation
    """
    __tablename__ = 'site_curation_team_member'
    __table_args__ = (
        UniqueConstraint('kitsa_id', 'user_id', 'role', name='uq_site_curation_team_member'),
        {'schema': 'kitsa'}
    )
    
    # Identifier    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    kitsa_id = Column(String(16), ForeignKey('kitsa.site_curation_master.kitsa_id'), nullable=False)
    
    # Main Columns
    user_id = Column(BigInteger, ForeignKey('users.users.id'), nullable=False)
    role = Column(Enum(SiteCurationTeamRole, schema='kitsa'), nullable=False)
    
    # Relationships
    curation_master = relationship("SiteCurationMaster", back_populates="team_member_history")
    user = relationship("User", back_populates="site_curation_team_members", foreign_keys=[user_id])