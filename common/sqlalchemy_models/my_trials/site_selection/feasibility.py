from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Float
from sqlalchemy.sql import text
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
import uuid

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.my_trials.site_selection.enum import FeasibilityFormStatus, FeasibilityFormResponseStatus


class FeasibilityFormQuestion(Base):
    """Global question bank for feasibility forms that can be reused across organizations"""
    __tablename__ = "feasibility_form_question_bank"
    __table_args__ = {'schema': 'site_selection'}
    
    id                      = Column(String(100), primary_key=True)  # Using question name as primary key
    
    # Question details
    question_text           = Column(Text, nullable=False)
    question_type           = Column(String(50), nullable=False)  # text, textarea, dropdown, radio, checkbox, date, number, etc.
    helper_text             = Column(Text)  # Helper text for the question
    
    # Configuration
    options                 = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)  # For dropdown, radio, checkbox options
    validation_rules        = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)  # Required, min/max, regex, etc.
    default_value           = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)
    
    # Categorization
    category                = Column(String(100))  # e.g., "Site Capabilities", "Experience", "Resources"
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    
    # Metadata
    is_active               = Column(Boolean, default=True, nullable=False)
    usage_count             = Column(Integer, default=0, nullable=False)  # Track how many times question is used


class FeasibilityFormOrg(Base):
    """Model for storing feasibility form definitions per organization"""
    __tablename__ = "feasibility_form_org"
    __table_args__ = (
        UniqueConstraint('form_uq_id', name='uq_feasibility_form_id'),
        {'schema': 'site_selection'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    form_uq_id              = Column(String(16), nullable=False, unique=True)
    org_id                  = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    site_selection_id       = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=False)
    
    # Form details
    title                   = Column(String(255), nullable=False)
    description             = Column(Text)
    status                  = Column(
        Enum(FeasibilityFormStatus, values_callable=lambda x: [e.value for e in x], schema='site_selection'),
        nullable=False,
        default=FeasibilityFormStatus.DRAFT
    )
    
    # Form structure - stores questions and workflow steps
    form_structure          = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)  # Stores questions, steps, field types
    
    # Metadata
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    notes                   = Column(Text)
    additional_info         = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)
    
    # Relationships
    organization            = relationship("Organization", backref="feasibility_forms_org", passive_deletes=True)
    site_selection          = relationship("MySiteSelection", backref="feasibility_forms", passive_deletes=True)
    forms_sent              = relationship("FeasibilityFormSent", back_populates="form", cascade="all, delete-orphan", passive_deletes=True)
    
    @classmethod
    def generate_form_id(cls):
        """Generate a unique form ID"""
        return f"ff-{uuid.uuid4().hex[:8]}"


class FeasibilityFormSent(Base):
    """Model for tracking organizations that a feasibility form is shared with"""
    __tablename__ = "feasibility_forms_sent"
    __table_args__ = (
        UniqueConstraint('form_uq_id', 'sender_org_id', 'response_org_id', name='uq_feasibility_form_org'),
        {'schema': 'site_selection'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    form_uq_id              = Column(String(16), ForeignKey('site_selection.feasibility_form_org.form_uq_id', ondelete="CASCADE"), nullable=False)
    site_selection_id        = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=True)
    sender_org_id           = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)  # Organization that sent the form
    response_org_id         = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)  # Organization receiving/responding to the form
    
    # Response tracking
    status                  = Column(
        Enum(FeasibilityFormResponseStatus, values_callable=lambda x: [e.value for e in x], schema='site_selection'),
        nullable=False,
        default=FeasibilityFormResponseStatus.SENT
    )
    
    # Metadata
    sent_at                 = Column(DateTime(timezone=True))
    responded_at            = Column(DateTime(timezone=True))
    score                   = Column(Float)
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    notes                   = Column(Text)
    
    # Relationships
    form                    = relationship("FeasibilityFormOrg", back_populates="forms_sent", passive_deletes=True)
    site_selection          = relationship("MySiteSelection", backref="feasibility_forms_sent", passive_deletes=True)
    sender_organization     = relationship("Organization", foreign_keys=[sender_org_id], backref="feasibility_forms_sent", passive_deletes=True)
    responder_organization  = relationship("Organization", foreign_keys=[response_org_id], backref="feasibility_forms_received", passive_deletes=True)


class FeasibilityFormResponse(Base):
    """Model for storing responses to feasibility forms"""
    __tablename__ = "feasibility_form_responses"
    __table_args__ = (
        UniqueConstraint('form_uq_id', 'sender_org_id', 'response_org_id', 'question_id', name='uq_feasibility_form_response'),
        {'schema': 'site_selection'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    form_uq_id              = Column(String(16), ForeignKey('site_selection.feasibility_form_org.form_uq_id', ondelete="CASCADE"), nullable=False)
    question_id             = Column(String(100), ForeignKey('site_selection.feasibility_form_question_bank.id', ondelete="CASCADE"), nullable=False)
    site_selection_id        = Column(BigInteger, ForeignKey('site_selection.my_site_selection.id', ondelete="CASCADE"), nullable=True)
    
    # Organization tracking
    sender_org_id           = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)  # Organization that sent the form
    response_org_id         = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)  # Organization that responded
    
    # Response data
    response_data           = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)  # Stores the actual response
    
    # Metadata
    responded_by            = Column(BigInteger, ForeignKey('users.users.id', ondelete="SET NULL"))
    notes                   = Column(Text)
    
    # Relationships
    form                    = relationship("FeasibilityFormOrg", backref="form_responses", passive_deletes=True)
    question                = relationship("FeasibilityFormQuestion", backref="responses", passive_deletes=True)
    site_selection          = relationship("MySiteSelection", backref="feasibility_form_responses", passive_deletes=True)
    sender_organization     = relationship("Organization", foreign_keys=[sender_org_id], backref="feasibility_responses_sent", passive_deletes=True)
    responder_organization  = relationship("Organization", foreign_keys=[response_org_id], backref="feasibility_responses_received", passive_deletes=True)
    user                    = relationship("User", backref="feasibility_form_responses", passive_deletes=True)
