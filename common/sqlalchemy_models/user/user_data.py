from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, UniqueConstraint, Enum

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.sites import QuestionFormFieldType, QuestionDataType


# -------------------------------------------------------------------------
# 1. CENTRALIZED QUESTION REGISTRY FOR USERS
# -------------------------------------------------------------------------

class UserDataQuestionGroups(Base):
    """
    Centralized registry of all data attributes that can be collected from any source for users
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'user_data_question_groups'
    __table_args__ = (
        UniqueConstraint('name', name='uq_user_data_question_groups'),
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
    questions = relationship("UserDataQuestionRegistry", back_populates="question_group", cascade="all, delete-orphan", passive_deletes=True)
    

class UserDataQuestionRegistry(Base): 
    """
    Centralized registry of all data attributes that can be collected from any source for users
    This serves as the master catalog connecting all source tables
    """
    __tablename__  = 'user_data_question_registry'
    __table_args__ = {'schema': 'users'}
    
    id = Column(String(100), primary_key=True)  # Using question name as primary key
    question_group_id = Column(BigInteger, ForeignKey('users.user_data_question_groups.id', ondelete='CASCADE'), nullable=False)
    
    # Core identification
    label   = Column(String(200), nullable=False)                # e.g., 'Type of user', 'Personal ID Number'
    
    # Categorization
    order            = Column(Integer, nullable=False, default=0)          # Order in which this question appears within the group
    category         = Column(String(100), nullable=False)                # e.g., 'Personal', 'Contact', 'Health'
    subcategory      = Column(String(100))                                # e.g., 'User Type', 'Address Details'  
    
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
    question_group   = relationship("UserDataQuestionGroups", back_populates="questions")
    answer_data      = relationship("UserDataAnswerRegistry", back_populates="questions")


# -------------------------------------------------------------------------
# 2. ANSWER REGISTRY DATA MODEL FOR USERS
# -------------------------------------------------------------------------

class UserDataAnswerRegistry(Base): 
    """
    User data answer registry - centralized registry of all data attributes 
    that can be collected from any source for users
    """
    __tablename__  = 'user_data_answer_registry'    
    __table_args__ = (
        UniqueConstraint('user_id', 'question_id', name='uq_user_data_answer_registry'),
        {'schema': 'users'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    
    # Core relationships
    user_id           = Column(BigInteger, ForeignKey('users.users.id', ondelete='CASCADE'), nullable=False)
    question_id       = Column(String(100), ForeignKey('users.user_data_question_registry.id', ondelete='RESTRICT'), nullable=False)
    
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
    user              = relationship("User", back_populates="answer_registry_data")
    questions         = relationship("UserDataQuestionRegistry", back_populates="answer_data")
