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



from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.sites.enums import DataCollectionMethod, FormFieldType


# -------------------------------------------------------------------------
# 1. CENTRALIZED QUESTION REGISTRY
# -------------------------------------------------------------------------

class QuestionRegistry(Base): 
    """
    Centralized registry of all data attributes that can be collected from any source
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'questions_registry'
    __table_args__ = {'schema': 'sites'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core identification
    name    = Column(String(100), nullable=False, unique=True)   # e.g., 'facility_type', 'phone_number'
    label   = Column(String(200), nullable=False)                # e.g., 'Type of facility', 'Phone Number'
    
    # Categorization
    category         = Column(String(100), nullable=False)                # e.g., 'Infrastructure', 'Contact', 'Business'
    subcategory      = Column(String(100))                                # e.g., 'Facility Type', 'Address Details'  
    
    # Attribute characteristics
    form_type      = Column(Enum(FormFieldType, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)
    answer_type    = Column(Enum(FormFieldType, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False) # For type casting                                   
    
    # System metadata
    source_tables    = Column(ARRAY(String(100)))                        
    is_active        = Column(Boolean, default=True)
    
    # Relationships
    google_data      = relationship("SiteGoogleMapsData", back_populates="questions", cascade="all, delete-orphan", passive_deletes=True)
    ctgov_data       = relationship("SiteCtGovData", back_populates="questions", cascade="all, delete-orphan", passive_deletes=True)
    public_data      = relationship("SitePublicSourceData", back_populates="questions", cascade="all, delete-orphan", passive_deletes=True)



# -------------------------------------------------------------------------
# 2. GOOGLE MAPS DATA MODEL
# -------------------------------------------------------------------------

class SiteGoogleMapsData(Base):
    """
    Google Maps source data with normalized structure
    """
    __tablename__  = 'site_google_maps_data'
    __table_args__ = (
        UniqueConstraint('site_id', 'question_id', name='uq_site_google_data'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    site_id           = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    question_id      = Column(BigInteger, ForeignKey('sites.questions_registry.id', ondelete='CASCADE'), nullable=False)
    
    # Source information
    source            = Column(String(512), nullable=False)                      # Google Maps API URL/endpoint
    method            = Column(Enum(DataCollectionMethod, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)  # API, SCRAPING, etc.
    category          = Column(String(100), nullable=False)
    subcategory       = Column(String(100))
    
    # Attribute and Value
    answer             = Column(Text)                                              # The actual value stored as TEXT
    answer_override    = Column(Text)
    not_mapped         = Column(JSONB, default={})
    
    # Collection metadata
    source_record_id  = Column(String(255))                          # Google Place ID, etc.
    
    # Timestamps
    source_updated_at = Column(DateTime)                             
    
    # Relationships
    site              = relationship("KitsaSite", back_populates="google_maps_data")
    questions         = relationship("QuestionRegistry", back_populates="google_data")




# -------------------------------------------------------------------------
# 3. CTGOV DATA MODEL  
# -------------------------------------------------------------------------


class SiteCtGovData(Base):
    """
    ClinicalTrials.gov source data with normalized structure
    """
    __tablename__  = 'site_ctgov_data'
    __table_args__ = (
        UniqueConstraint('site_id', 'question_id', name='uq_site_ctgov_data'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    site_id           = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    question_id       = Column(BigInteger, ForeignKey('sites.questions_registry.id'), nullable=False)
    
    # Source information
    source            = Column(String(512), nullable=False)                      
    method            = Column(Enum(DataCollectionMethod, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)  
    category          = Column(String(100), nullable=False)
    subcategory       = Column(String(100))
    
    # Attribute and Value              
    answer             = Column(Text)                                              
    answer_override    = Column(Text)
    not_mapped         = Column(JSONB, default=False)
    
    # Collection metadata
    source_record_id  = Column(String(255))                          
    
    # Timestamps
    source_updated_at = Column(DateTime)                             
    
    # Relationships
    site              = relationship("KitsaSite", back_populates="ctgov_data")
    questions         = relationship("QuestionRegistry", back_populates="ctgov_data")



# -------------------------------------------------------------------------
# 4. PUBLIC SOURCE DATA MODEL
# -------------------------------------------------------------------------

class SitePublicSourceData(Base):
    """
    Other public sources (NPI Registry, State databases, etc.) with normalized structure
    """
    __tablename__  = 'site_public_source_data'
    __table_args__ = (
        UniqueConstraint('site_id', 'question_id', name='uq_site_public_data'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    site_id           = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    question_id       = Column(BigInteger, ForeignKey('sites.questions_registry.id'), nullable=False)
    
    # Source information
    source            = Column(String(512), nullable=False)                      
    method            = Column(Enum(DataCollectionMethod, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)
    category          = Column(String(100), nullable=False)
    subcategory       = Column(String(100))
    
    # Attribute and Value
    answer             = Column(Text)                                              
    answer_override    = Column(Text)
    not_mapped         = Column(JSONB, default=False)
    
    # Collection metadata
    source_record_id  = Column(String(255))                          
    
    # Timestamps
    source_updated_at = Column(DateTime)                            
    
    # Relationships
    site              = relationship("KitsaSite", back_populates="public_source_data")
    questions         = relationship("QuestionRegistry", back_populates="public_data")