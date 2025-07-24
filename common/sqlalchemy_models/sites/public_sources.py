from sqlalchemy import (
    Column,
    String,
    Boolean,
    Integer,
    BigInteger,
    ForeignKey,
    Text,
    DateTime,
    UniqueConstraint,
    Numeric,
    Enum
)

from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
import enum

from common.sqlalchemy_models.base_class import Base



from common.sqlalchemy_models.sites.site import KitsaSite

class PublicSourceType(enum.Enum):
    """Types of public data sources"""
    GOOGLE_MAPS = "google_maps"
    NPI_REGISTRY = "npi_registry"
    COMBINED  = "combined"

# -------------------------------------------------------------------------
# Main Public Source Data Table
# -------------------------------------------------------------------------

class SitePublicSourceData(Base):
    """
    Main table for storing public source data linked to sites
    """
    __tablename__ = 'site_public_source_data'
    __table_args__ = (
        UniqueConstraint('site_id', name='uq_site_public_source_data'),
        {'schema': 'sites'}
    )
    id       = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id  = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)

    # Source specific fields
    primary_source = Column(Enum(PublicSourceType, schema='sites'), nullable=False)
    source_id      = Column(String(255), nullable=False)
    source_url     = Column(String(512))


    # Basic fields 
    name            = Column(String(255), nullable=False)
    phone_number    = Column(String(255))
    website         = Column(String(512))
    business_status = Column(String(255))
    verified        = Column(Boolean, default=False)

    # Primary Address fields
    latitude       = Column(Numeric(10, 6))
    longitude      = Column(Numeric(10, 6))
    full_address   = Column(String(512))
    street_address = Column(String(255))
    city           = Column(String(100))
    state          = Column(String(100))
    zipcode        = Column(String(20))
    country        = Column(String(100))

    # Business Related Fields
    primary_type = Column(String(100))  # Medical clinic, Hospital, etc.
    subtypes     = Column(ARRAY(String(100))) # Nephrologist, Oncologist, etc.
    summary      = Column(Text)
    
    thumbnail_url = Column(String(512))
    other_images  = Column(ARRAY(String(512)))
    review_count  = Column(Integer)
    rating        = Column(Numeric(3, 2))
    
    wheelchair_accessible_entrance    = Column(Boolean)
    wheelchair_accessible_parking_lot = Column(Boolean)
    wheelchair_accessible_restroom    = Column(Boolean)
    has_restroom                      = Column(Boolean)

    appointment_required              = Column(Boolean)
    appointments_recommended          = Column(Boolean)

    accepts_credit_cards              = Column(Boolean)
    accepts_debit_cards               = Column(Boolean)
    accepts_nfc_mobile_payments       = Column(Boolean)
    
    has_parking_lot                   = Column(Boolean)
    
    # NPI specific fields - Authorized Official
    authorized_official_first_name = Column(String(100))
    authorized_official_last_name  = Column(String(100))
    authorized_official_title      = Column(String(100))
    authorized_official_telephone  = Column(String(20))
    
    # NPI specific fields - Primary Specialty
    primary_taxonomy_code = Column(String(12))
    primary_taxonomy_desc = Column(String(255))
    
    # NPI specific fields - Other Names
    other_names     = Column(String(255))
    other_name_type = Column(String(255))
    
    # Data quality and metadata
    last_updated_source = Column(DateTime)

    # Relationships
    site          = relationship("KitsaSite", backref="public_source_data")
    npi_addresses = relationship("SitePublicSourceNPIAddress", backref="public_source_data", cascade="all, delete-orphan")
    working_hours = relationship("SitePublicSourceWorkingHours", back_populates="public_source_data", cascade="all, delete-orphan")



# -------------------------------------------------------------------------
# Working Hours Table
# -------------------------------------------------------------------------


class SitePublicSourceWorkingHours(Base):
    """
    Working hours for public source data (from Google Maps)
    """
    __tablename__ = 'site_public_source_working_hours'
    __table_args__ = (
        UniqueConstraint('public_source_data_id', 'day_of_week', name='uq_working_hours_day'),
        {'schema': 'sites'}
    )
    
    id                     = Column(BigInteger, primary_key=True, autoincrement=True)
    public_source_data_id  = Column(BigInteger, ForeignKey('sites.site_public_source_data.id', ondelete='CASCADE'), nullable=False)
    
    # Day and hours
    day_of_week = Column(String(10), nullable=False)  # monday, tuesday, wednesday, etc.
    is_closed   = Column(Boolean, default=False)      # True if closed on this day
    open_time   = Column(String(10))                  # e.g., "9:00 AM"
    close_time  = Column(String(10))                  # e.g., "5:00 PM"
    
    # For places with multiple time slots per day (e.g., lunch break)
    additional_hours = Column(JSONB)  # [{"open": "1:00 PM", "close": "5:00 PM"}]
    
    # Relationship
    public_source_data = relationship("SitePublicSourceData", back_populates="working_hours")




# -------------------------------------------------------------------------
# Separate NPI Address Table
# -------------------------------------------------------------------------

class SitePublicSourceNPIAddress(Base):
    """
    NPI provider addresses (separate from Google Maps address)
    """
    __tablename__ = 'site_public_source_npi_addresses'
    __table_args__ = {'schema': 'sites'}
    
    id                     = Column(BigInteger, primary_key=True, autoincrement=True)
    public_source_data_id  = Column(BigInteger, ForeignKey('sites.site_public_source_data.id', ondelete='CASCADE'), nullable=False)
    
    # Address details
    address_purpose = Column(String(20), nullable=False)   # LOCATION or MAILING
    address_1       = Column(String(255), nullable=False)
    address_2       = Column(String(255))
    city            = Column(String(100), nullable=False)
    state           = Column(String(100))
    postal_code     = Column(String(20))
    country_name    = Column(String(100))
    
    # Contact information
    telephone_number = Column(String(20))
    fax_number       = Column(String(20))
    
    # Relationship
    public_source_data = relationship("SitePublicSourceData", back_populates="npi_addresses")



