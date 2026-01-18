from sqlalchemy import ( Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, Float)

from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY



from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.sites import QuestionFormFieldType, QuestionDataType


# -------------------------------------------------------------------------
# 1. CENTRALIZED QUESTION REGISTRY FOR ORGANIZATIONS
# -------------------------------------------------------------------------

class OrgDataQuestionGroups(Base):
    """
    Centralized registry of all data attributes that can be collected from any source for organizations
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'org_data_question_groups'
    __table_args__ = (
        UniqueConstraint('name', name='uq_org_data_question_groups'),
        {'schema': 'users'}
    )

    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core identification
    name    = Column(String(100), nullable=False)   # e.g., Group Name - capabilities_experience
    label   = Column(String(512), nullable=False)   # e.g., Group Label - Capabilities and Experience

    order     = Column(Integer, nullable=False, default=0)  # Order in which this group appears
    is_active = Column(Boolean, nullable=False, default=True)
    is_public = Column(Boolean, nullable=False, default=False)

    # Relationships
    questions = relationship("OrgDataQuestionRegistry", back_populates="question_group", cascade="all, delete-orphan", passive_deletes=True)
    

class OrgDataQuestionRegistry(Base): 
    """
    Centralized registry of all data attributes that can be collected from any source for organizations
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'org_data_question_registry'
    __table_args__ = {'schema': 'users'}
    
    id = Column(String(100), primary_key=True)  # Using question name as primary key
    question_group_id = Column(BigInteger, ForeignKey('users.org_data_question_groups.id', ondelete='CASCADE'), nullable=False)
    
    # Core identification
    label   = Column(String(200), nullable=False)                # e.g., 'Type of organization', 'Business Registration Number'
    
    # Categorization
    order            = Column(Integer, nullable=False, default=0)          # Order in which this question appears within the group
    category         = Column(String(100), nullable=False)                # e.g., 'Infrastructure', 'Contact', 'Business'
    subcategory      = Column(String(100))                                # e.g., 'Organization Type', 'Address Details'  
    
    # Attribute characteristics
    form_field_type     = Column(Enum(QuestionFormFieldType, values_callable=lambda x: [e.value for e in x], schema='users'))
    answer_data_type    = Column(Enum(QuestionDataType, values_callable=lambda x: [e.value for e in x], schema='users'))

    is_required       = Column(Boolean, nullable=False, default=False)  # Is this question mandatory?
    default_value     = Column(JSONB, nullable=False, default={})
    allow_multiple    = Column(Boolean)
    allowed_values    = Column(JSONB, nullable=False, default={})
    
    # System metadata
    is_active        = Column(Boolean, nullable=False, default=True)
    
    # Relationships
    question_group   = relationship("OrgDataQuestionGroups", back_populates="questions")
    answer_data      = relationship("OrgDataAnswerRegistry", back_populates="questions")


# -------------------------------------------------------------------------
# 2. ANSWER REGISTRY DATA MODEL FOR ORGANIZATIONS
# -------------------------------------------------------------------------

class OrgDataAnswerRegistry(Base): 
    """
    Organization data answer registry - centralized registry of all data attributes 
    that can be collected from any source for organizations
    """
    __tablename__  = 'org_data_answer_registry'    
    __table_args__ = (
        UniqueConstraint('org_id', 'question_id', name='uq_org_public_data'),
        {'schema': 'users'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    org_id            = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    question_id       = Column(String(100), ForeignKey('users.org_data_question_registry.id', ondelete='RESTRICT'), nullable=False)
    
    # Source information
    value_public      = Column(JSONB, nullable=False, default={})  # Store raw JSON from public sources
    value_google      = Column(JSONB, nullable=False, default={})  # Store raw JSON from Google
    value_ai          = Column(JSONB, nullable=False, default={})  # Store raw JSON from AI
    value_override    = Column(JSONB, nullable=False, default={})  # Override values for any source

    source_id_public  = Column(String(255))
    source_id_google  = Column(String(255)) 
    
    # Attribute and Value
    is_active         = Column(Boolean, nullable=False, default=True)
    
    # Relationships
    organization      = relationship("Organization", back_populates="answer_registry_data")
    questions         = relationship("OrgDataQuestionRegistry", back_populates="answer_data")


# -------------------------------------------------------------------------
# 3. ORG PUBLIC SOURCE DATA MODEL
# -------------------------------------------------------------------------

class OrgDataPublicSource(Base):
    """
    Organization public source data
    Other public sources (business registries, public databases, etc.) with normalized structure
    """
    __tablename__  = 'org_data_public_source'
    __table_args__ = (
        UniqueConstraint('org_id', 'field_name', name='uq_org_data_public_source'),
        {'schema': 'users'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    org_id            = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    field_name        = Column(String(256), nullable=False)
    field_label       = Column(String(512), nullable=False)  # e.g., 'Tax ID', 'Business Registration Number'
    field_data_type   = Column(Enum(QuestionDataType, values_callable=lambda x: [e.value for e in x], schema='users'), nullable=False, default=QuestionDataType.STRING)
    field_value       = Column(JSONB,default={},nullable=False)
    
    # Source information
    category          = Column(String(100))
    subcategory       = Column(String(100))
    
    
    # Collection metadata
    source_record_id  = Column(String(255))
    
    # Timestamps
    source_updated_at = Column(DateTime)                                                
    
    # Relationships
    organization      = relationship("Organization", back_populates="public_source_data")
