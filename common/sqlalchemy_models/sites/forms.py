from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, ForeignKeyConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.sites.enums import FormFieldType, FormStatus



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
    is_active = Column(Boolean, server_default='true', nullable=False)
    category = Column(String(100), index=True)  # Type of form (e.g., "site_qualification", "sponsor_specific")
    
    # Standard tracking columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships
    sections = relationship("FormSection", back_populates="template", cascade="all, delete-orphan")
    submissions = relationship("FormSubmission", back_populates="template")


class FormSection(Base):
    """
    Sections within a form template.
    Used to group related fields together.
    """
    __tablename__ = 'form_sections'
    __table_args__ = {'schema': 'sites'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    template_id = Column(BigInteger, ForeignKey('sites.form_templates.id', ondelete='CASCADE'), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    order = Column(Integer, nullable=False)
    is_required = Column(Boolean, server_default='true', nullable=False)
    conditional_logic = Column(JSONB)  # Logic for showing/hiding the section
    
    # Standard tracking columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships
    template = relationship("FormTemplate", back_populates="sections")
    fields = relationship("FormField", back_populates="section", cascade="all, delete-orphan")


class FormField(Base):
    """
    Individual fields within a form section.
    Defines the type, validation rules, and conditional logic for each field.
    """
    __tablename__ = 'form_fields'
    __table_args__ = (
        UniqueConstraint('section_id', 'field_key', name='uq_form_field_section_key'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id = Column(BigInteger, ForeignKey('sites.form_sections.id', ondelete='CASCADE'), nullable=False, index=True)
    field_key = Column(String(100), nullable=False)  # Machine-readable key 
    label = Column(String(255), nullable=False)  # Human-readable field label
    field_type = Column(Enum(FormFieldType, schema='sites'), nullable=False)
    description = Column(Text)
    placeholder = Column(String(255))
    default_value = Column(Text)
    options = Column(JSONB)  # For select/multiselect: [{"value": "option1", "label": "Option 1"}]
    validation_rules = Column(JSONB)  # Validation rules like min, max, pattern, etc.
    order = Column(Integer, nullable=False)
    is_required = Column(Boolean, server_default='false', nullable=False)
    is_hidden = Column(Boolean, server_default='false', nullable=False)
    conditional_logic = Column(JSONB)  # Logic for showing/hiding the field
    
    # Standard tracking columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships
    section = relationship("FormSection", back_populates="fields")
    values = relationship("FormSubmissionValue", back_populates="field")


class FormSubmission(Base):
    """
    An instance of a form that has been submitted.
    Contains metadata about the submission and links to values.
    """
    __tablename__ = 'form_submissions'
    __table_args__ = (
        UniqueConstraint('template_id', 'submission_id', name='uq_form_submission_id'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    template_id = Column(BigInteger, ForeignKey('sites.form_templates.id'), nullable=False, index=True)
    submission_id = Column(String(36), nullable=False)  # UUID for the submission
    user_id = Column(BigInteger, ForeignKey('users.users.id'), nullable=True, index=True)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=True, index=True)
    status = Column(Enum(FormStatus, schema='sites'), nullable=False, server_default='draft', index=True)
    
    # Submission metadata
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    
    # Review information
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(BigInteger, nullable=True)
    reviewer_comments = Column(Text)
    
    # Standard tracking columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships
    template = relationship("FormTemplate", back_populates="submissions")
    values = relationship("FormSubmissionValue", back_populates="submission", cascade="all, delete-orphan")
    attachments = relationship("FormAttachment", back_populates="submission", cascade="all, delete-orphan")
    site_links = relationship("SiteSubmittedForm", back_populates="submission", cascade="all, delete-orphan")


class FormSubmissionValue(Base):
    """
    Individual values submitted in a form.
    Stores values based on the field type.
    """
    __tablename__ = 'form_submission_values'
    __table_args__ = (
        UniqueConstraint('submission_id', 'field_id', name='uq_form_submission_field'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey('sites.form_submissions.id', ondelete='CASCADE'), nullable=False, index=True)
    field_id = Column(BigInteger, ForeignKey('sites.form_fields.id'), nullable=False)
    field_key = Column(String(100), nullable=False, index=True)
    
    # Store values based on type
    value = Column(Text)  # For simple text values
    value_json = Column(JSONB)  # For complex/structured values
    file_url = Column(String(512))  # For file uploads, reference to storage
    
    # Standard tracking columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships
    submission = relationship("FormSubmission", back_populates="values")
    field = relationship("FormField", back_populates="values")


class FormAttachment(Base):
    """
    Attachments uploaded as part of a form submission.
    """
    __tablename__ = 'form_attachments'
    __table_args__ = (
        UniqueConstraint('submission_id', 'field_id', name='uq_sites_form_attachments'),
        {'schema': 'sites'}
    )    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    submission_id = Column(BigInteger, ForeignKey('sites.form_submissions.id', ondelete='CASCADE'), nullable=False, index=True)
    field_id = Column(BigInteger, ForeignKey('sites.form_fields.id'), nullable=True)
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(100), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_url = Column(String(512), nullable=False)
    description = Column(Text)
    
    # Standard tracking columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships
    submission = relationship("FormSubmission", back_populates="attachments")


class SiteSubmittedForm(Base):
    """
    Links a site to a form submission.
    This allows tracking which forms have been submitted by a site.
    """
    __tablename__ = 'site_submitted_forms'
    __table_args__ = (
        UniqueConstraint('site_id', 'form_submission_id', name='uq_site_form_submission'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    # Change ondelete='CASCADE' to ondelete='SET NULL' if you want to keep the record
    # Or keep ondelete='CASCADE' if you want to delete the record when the site is deleted
    # But ensure the relationship doesn't cascade delete back to the site
    site_id = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False, index=True)
    form_submission_id = Column(BigInteger, ForeignKey('sites.form_submissions.id', ondelete='CASCADE'), nullable=False)
    form_type = Column(String(100), nullable=False, index=True)
    
    # Standard tracking columns
    created_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    created_by = Column(BigInteger, nullable=True)
    updated_at = Column(DateTime(timezone=True), server_default='now()', nullable=False)
    updated_by = Column(BigInteger, nullable=True)
    
    # Relationships - explicitly set passive_deletes=True to prevent SQLAlchemy from cascading deletes
    site = relationship("KitsaSite", back_populates="submitted_forms", passive_deletes=True)
    submission = relationship("FormSubmission", back_populates="site_links")