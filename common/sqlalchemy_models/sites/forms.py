from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.sites.site import DataSource, KitsaSite

class FormQuestionType(enum.Enum):
    TEXT        = "text"
    TEXTAREA    = "textarea" 
    NUMBER      = "number"
    DATE        = "date"
    BOOLEAN     = "boolean"
    SELECT      = "select"
    MULTISELECT = "multiselect"
    FILE        = "file"
    EMAIL       = "email"
    PHONE       = "phone"


class FormTemplate(Base):
    """
    Template for forms that can be filled out by sites.
    Contains metadata about the form and its structure.
    """
    __tablename__ = 'form_templates'
    __table_args__ = (
        UniqueConstraint('name', 'version', name='uq_form_template_name_version'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    version = Column(String(50), nullable=False)
    is_active = Column(Boolean, default=True)
    category = Column(String(100), index=True)  # Type of form (e.g., "site_qualification", "sponsor_specific")
    
    # Relationships
    submissions = relationship("SiteSubmittedForm", back_populates="template")
    questions = relationship("FormQuestion", back_populates="template", cascade="all, delete-orphan")


class FormQuestion(Base):
    """
    Individual question within a form template.
    Defines the structure and validation rules for form fields.
    """
    __tablename__ = 'form_questions'
    __table_args__ = (
        UniqueConstraint('template_id', 'question_key', name='uq_form_question_key'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    template_id = Column(BigInteger, ForeignKey('sites.form_templates.id'), nullable=False, index=True)
    question_key = Column(String(100), nullable=False)  # Machine-readable key 
    label = Column(String(255), nullable=False)  # Human-readable question label
    description = Column(Text)
    question_type = Column(Enum(FormQuestionType), nullable=False)
    mandatory = Column(Boolean, default=False)
    order = Column(Integer, nullable=False)
    options = Column(JSONB)  # For select/multiselect: [{"value": "option1", "label": "Option 1"}]
    validation = Column(JSONB)  # Validation rules like min, max, pattern, etc.
    dependent_on = Column(String(100))  # Question key this depends on
    dependency_condition = Column(JSONB)  # Condition for showing this question
    
    # Relationships
    template = relationship("FormTemplate", back_populates="questions")
    answers = relationship("FormAnswer", back_populates="question")


class FormSubmissionStatus(enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    VERIFIED = "verified"
    REJECTED = "rejected"
    REQUIRES_UPDATE = "requires_update"


class SiteSubmittedForm(Base):
    """
    An instance of a form that has been submitted by a site.
    Contains metadata about the submission and links to answers.
    """
    __tablename__ = 'form_submitted'
    __table_args__ = (
        # A site can submit the same template multiple times, but we might want to ensure uniqueness 
        # if there are forms that should only be filled once
        # UniqueConstraint('site_id', 'template_id', name='uq_site_form_template'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True)
    template_id = Column(BigInteger, ForeignKey('sites.form_templates.id'), nullable=False, index=True)
    
    # Submission metadata
    submitted_by = Column(String(255))  # User who submitted the form
    submitted_at = Column(DateTime, default=datetime.now(timezone.utc))
    status = Column(Enum(FormSubmissionStatus), default=FormSubmissionStatus.SUBMITTED, index=True)
    
    # Review information
    reviewed_by = Column(String(255))
    reviewed_at = Column(DateTime)
    
    # Verification information
    verified_by = Column(String(255))
    verified_at = Column(DateTime)
    
    # Rejection/Update request information
    rejected_by = Column(String(255))
    rejected_at = Column(DateTime)
    rejection_reason = Column(Text)
    
    # General notes
    notes = Column(Text)
    
    # Form data 
    original_data = Column(JSONB)  # Original submitted data for compatibility
    
    # Expiration (if form data is time-sensitive)
    effective_date = Column(DateTime)
    expiration_date = Column(DateTime)
    
    # Relationships
    site = relationship("KitsaSite", back_populates="forms")
    template = relationship("FormTemplate", back_populates="submissions")
    answers = relationship("FormAnswer", back_populates="submission", cascade="all, delete-orphan")


class FormAnswer(Base):
    """
    Individual answers to questions in a submitted form.
    Stores values based on the question type.
    """
    __tablename__ = 'form_answers'
    __table_args__ = (
        UniqueConstraint('submission_id', 'question_id', name='uq_form_submission_question'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey('sites.form_submitted.id'), nullable=False, index=True)
    question_id = Column(BigInteger, ForeignKey('sites.form_questions.id'), nullable=False, index=True)
    
    # Store answers based on type
    text_value = Column(Text)
    number_value = Column(Numeric)
    boolean_value = Column(Boolean)
    date_value = Column(DateTime)
    array_value = Column(JSONB)  # For multiselect
    file_ref = Column(String(512))  # For file uploads, reference to storage
    
    
    # Verification status (for individual answer verification)
    is_verified = Column(Boolean, default=False)
    verified_by = Column(String(255))
    verified_at = Column(DateTime)
    verification_notes = Column(Text)
    
    # Relationships
    submission = relationship("SiteSubmittedForm", back_populates="answers")
    question = relationship("FormQuestion", back_populates="answers")