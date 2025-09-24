from sqlalchemy import ( Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, Float)

from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY



from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.sites.enums import QuestionFormFieldType, QuestionDataType
from common.models.site_models import RecruitmentStatus


# -------------------------------------------------------------------------
# 1. CENTRALIZED QUESTION REGISTRY
# -------------------------------------------------------------------------

class SiteDataQuestionGroups(Base):
    """
    Centralized registry of all data attributes that can be collected from any source
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'site_data_question_groups'
    __table_args__ = (
        UniqueConstraint('name', name='uq_site_data_question_groups'),
        {'schema': 'sites'}
    )

    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core identification
    name    = Column(String(100), nullable=False)   # e.g., Group Name - capabilities_experience
    label   = Column(String(512), nullable=False)   # e.g., Group Label - Capabilities and Experience

    order     = Column(Integer, nullable=False, default=0)  # Order in which this group appears
    is_active = Column(Boolean, nullable=False, default=True)
    is_public = Column(Boolean, nullable=False, default=False)

    # Relationships
    questions = relationship("SiteDataQuestionRegistry", back_populates="question_group", cascade="all, delete-orphan", passive_deletes=True)
    

class SiteDataQuestionRegistry(Base): 
    """
    Centralized registry of all data attributes that can be collected from any source
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'site_data_question_registry'
    __table_args__ = {'schema': 'sites'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    question_group_id = Column(BigInteger, ForeignKey('sites.site_data_question_groups.id', ondelete='CASCADE'), nullable=False)
    
    # Core identification
    name    = Column(String(100), nullable=False, unique=True)   # e.g., 'facility_type', 'phone_number'
    label   = Column(String(200), nullable=False)                # e.g., 'Type of facility', 'Phone Number'
    
    # Categorization
    order            = Column(Integer, nullable=False, default=0)          # Order in which this question appears within the group
    category         = Column(String(100), nullable=False)                # e.g., 'Infrastructure', 'Contact', 'Business'
    subcategory      = Column(String(100))                                # e.g., 'Facility Type', 'Address Details'  
    
    # Attribute characteristics
    form_field_type     = Column(Enum(QuestionFormFieldType, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)
    answer_data_type    = Column(Enum(QuestionDataType, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)

    is_required       = Column(Boolean, nullable=False, default=False)  # Is this question mandatory?
    default_value     = Column(JSONB, nullable=False, default={})
    allow_multiple    = Column(Boolean, nullable=False, default=False)
    allowed_values    = Column(JSONB, nullable=False, default={})
    
    # System metadata
    is_active        = Column(Boolean, nullable=False, default=True)
    
    # Relationships
    question_group   = relationship("SiteDataQuestionGroups", back_populates="questions")
    answer_data      = relationship("SiteDataAnswerRegistry", back_populates="questions", cascade="all, delete-orphan", passive_deletes=True)


class SiteDataAnswerRegistry(Base): 
    """
    Centralized registry of all data attributes that can be collected from any source
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'site_data_answer_registry'    
    __table_args__ = (
        UniqueConstraint('site_id', 'question_id', name='uq_site_public_data'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    site_id           = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    question_id       = Column(BigInteger, ForeignKey('sites.site_data_question_registry.id', ondelete='CASCADE'), nullable=False)
    
    # Source information
    value_ctgov       = Column(JSONB, default={})  # Store raw JSON from CT.gov
    value_google      = Column(JSONB, default={})  # Store raw JSON from Google
    value_public      = Column(JSONB, default={})  # Store raw JSON from public
    value_ai          = Column(JSONB, default={})  # Store raw JSON from CT.gov
    value_override    = Column(JSONB, default={})  # Override values for any source

    source_id_ctgov   = Column(Integer)  
    source_id_google  = Column(Integer) 
    source_id_public  = Column(Integer)
    
    # Attribute and Value
    is_active         = Column(Boolean, nullable=False, default=True)
    
    # Relationships
    site              = relationship("KitsaSite", back_populates="answer_registry_data")
    questions         = relationship("SiteDataQuestionRegistry", back_populates="answer_data")


# -------------------------------------------------------------------------
# 2. CTGOV Trials
# -------------------------------------------------------------------------

class SiteDataCtGovTrials(Base):
    """
    CT.gov source data with normalized structure
    """
    __tablename__  = 'site_data_ctgov_trials'
    __table_args__ = (
        UniqueConstraint('site_id', 'trial_id', name='uq_site_data_ctgov_trials'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    trial_id            = Column(String(100), ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)

    from_user           = Column(Boolean, nullable=False, default=False)
    recruitment_status  = Column(Enum(RecruitmentStatus, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=True)
    is_visible          = Column(Boolean, nullable=False, default=True)

    tags                = Column(ARRAY(String), server_default='{}')
    notes               = Column(Text)
    # Relationships
    site              = relationship("KitsaSite", back_populates="ctgov_data")    


# -------------------------------------------------------------------------
# 2. GOOGLE MAPS DATA MODEL
# -------------------------------------------------------------------------

class SiteDataGoogleMaps(Base):
    """
    Google Maps source data with normalized structure
    """
    __tablename__  = 'site_data_google_maps'
    __table_args__ = (
        UniqueConstraint('site_id', 'field_name', name='uq_site_data_google_maps'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    site_id           = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    field_name        = Column(String(256), nullable=False)
    field_label       = Column(String(512), nullable=False)  # e.g., 'Google Place ID', 'Formatted Address'
    field_data_type   = Column(Enum(QuestionDataType, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)
    field_value       = Column(JSONB)
    
    # Source information
    category          = Column(String(100))
    subcategory       = Column(String(100))
    
    
    # Collection metadata
    source_record_id  = Column(String(255))                          # Google Place ID, etc.
    
    # Timestamps
    source_updated_at = Column(DateTime)                             
    
    # Relationships
    site              = relationship("KitsaSite", back_populates="google_maps_data")


# -------------------------------------------------------------------------
# 4. PUBLIC SOURCE DATA MODEL
# -------------------------------------------------------------------------

class SiteDataPublicSource(Base):
    """
    Other public sources (NPI Registry, State databases, etc.) with normalized structure
    """
    __tablename__  = 'site_data_public_source'
    __table_args__ = (
        UniqueConstraint('site_id', 'field_name', name='uq_site_data_public_source'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    site_id           = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    field_name        = Column(String(256), nullable=False)
    field_label       = Column(String(512), nullable=False)  # e.g., 'Google Place ID', 'Formatted Address'
    field_data_type   = Column(Enum(QuestionDataType, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False)
    field_value       = Column(JSONB)
    
    # Source information
    category          = Column(String(100))
    subcategory       = Column(String(100))
    
    
    # Collection metadata
    source_record_id  = Column(String(255))
    
    # Timestamps
    source_updated_at = Column(DateTime)                                                
    
    # Relationships
    site              = relationship("KitsaSite", back_populates="public_source_data")