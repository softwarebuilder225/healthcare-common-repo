from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, ForeignKeyConstraint, text
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class  import Base
from common.sqlalchemy_models.sites.enums import DataSource, MetricValueType, MetricCategory



class SiteStatistics(Base):
    """
    Core site statistics for display on site cards and dashboards.
    These are frequently accessed, pre-computed metrics.
    """
    __tablename__ = 'site_statistics' 
    __table_args__ = (
        UniqueConstraint('site_id', name='uq_site_statistics'),
        {'schema': 'sites'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id                     = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True, unique=True)
    
    # Trial statistics  
    active_trials_count         = Column(Integer, default=0)
    recruiting_trials_count     = Column(Integer, default=0)
    completed_trials_count      = Column(Integer, default=0)
    total_trials_count          = Column(Integer, default=0)

    # Sponsor statistics    
    unique_sponsors_count       = Column(Integer, default=0)
    sponsor_list                = Column(JSONB)  # List of {sponsor_id, sponsor_name, trial_count}
    sponsor_list_manual         = Column(JSONB)  # List of {sponsor_id, sponsor_name, trial_count} for manual entry

    # Condition statistics  
    unique_conditions_count     = Column(Integer, default=0)
    top_conditions              = Column(JSONB)  # List of {condition_name, trial_count}
    all_conditions              = Column(JSONB)  # List of all conditions associated with the site
    all_conditions_manual       = Column(JSONB)  # List of all conditions for manual entry

    # Performance metrics   
    total_patients              = Column(Integer, default=0)
    total_patients_manual       = Column(Integer, default=0)
    total_enrolled_patients     = Column(Integer, default=0)
    total_screened_patients     = Column(Integer, default=0)

    avg_enrollment_rate         = Column(Numeric(10, 2))          # Average patients enrolled per month
    avg_screening_failure_rate  = Column(Numeric(5, 2))    # Percentage
    avg_retention_rate          = Column(Numeric(5, 2))            # Percentage
    
    # Recruitment status summary
    recruitment_status_summary  = Column(JSONB)  # {'active': count, 'completed': count, etc.}
    
    # Time-based metrics
    first_trial_date            = Column(DateTime)
    last_trial_date             = Column(DateTime)
    
    # Relationship - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="statistics", uselist=False, passive_deletes=True)


class SiteMetricDefinition(Base):
    """
    Definitions for all possible metrics that can be tracked for sites.
    This serves as a registry of available metrics.
    """
    __tablename__ = 'site_metric_definitions'  # ✓ Plural
    __table_args__ = (
        UniqueConstraint('metric_key', name='uq_metric_definition_key'),
        {'schema': 'sites'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    metric_key          = Column(String(100), nullable=False, unique=True, index=True)
    display_name        = Column(String(255), nullable=False)
    description         = Column(Text)
    metric_category     = Column(Enum(MetricCategory), nullable=False)
    metric_value_type   = Column(Enum(MetricValueType), nullable=False)

    unit                = Column(String(50))  # e.g., "percent", "days", "patients"
    min_value           = Column(Numeric)  # For numeric or rating types
    max_value           = Column(Numeric)  # For numeric or rating types
    options             = Column(JSONB)  # For metrics with predefined options
    category            = Column(String(100), index=True)  # For grouping related metrics
    is_public           = Column(Boolean, server_default='true', nullable=False),
    source_description  = Column(Text)  # Description of how this metric is sourced/calculated

    
    # Relationships
    values = relationship("SiteMetricValue", back_populates="definition")


class SiteMetricValue(Base):
    """
    Normalized storage for all site metrics, both standard and custom.
    Provides flexible storage for any number of metrics per site.
    """
    __tablename__ = 'site_metric_values'  # ✓ Plural
    __table_args__ = (
        UniqueConstraint('site_id', 'definition_id', name='uq_site_metric_values'),
        {'schema': 'sites'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True)
    definition_id       = Column(BigInteger, ForeignKey('sites.site_metric_definitions.id'), nullable=False, index=True)
    
    # Value fields based on metric type
    numeric_value       = Column(Numeric)
    boolean_value       = Column(Boolean)
    text_value          = Column(Text)
    json_value          = Column(JSONB)
    date_value          = Column(DateTime)
    
    # Metadata
    source              = Column(Enum(DataSource, schema='sites'), nullable=False)
    source_reference    = Column(String(255))  # Reference to form, calculation, import, etc.
    confidence_score    = Column(Numeric(5, 2))  # How confident we are in this value (0-100)
    calculated_at       = Column(DateTime, default=datetime.now(timezone.utc))
    effective_date      = Column(DateTime)  # When this metric value became effective
    expiration_date     = Column(DateTime)  # When this metric value expires

    
    # Relationships - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="metrics", passive_deletes=True)
    definition = relationship("SiteMetricDefinition", back_populates="values")


class SiteStatisticsSnapshot(Base):
    """
    Historical snapshots of site statistics for trend analysis.
    This allows tracking how site metrics change over time.
    """
    __tablename__ = 'site_statistics_snapshots'  # ✓ Plural
    __table_args__ = (
        UniqueConstraint('site_id', 'snapshot_date', name='uq_site_statistics_snapshot'),
        {'schema': 'sites'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id                     = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True)
    snapshot_date               = Column(DateTime, nullable=False, default=datetime.now(timezone.utc))
    
    # Core metrics at time of snapshot
    total_patients_count        = Column(Integer)
    active_trials_count         = Column(Integer)
    recruiting_trials_count     = Column(Integer)
    completed_trials_count      = Column(Integer)
    unique_sponsors_count       = Column(Integer)
    unique_conditions_count     = Column(Integer)
    avg_enrollment_rate         = Column(Numeric(10, 2))
    avg_screening_failure_rate  = Column(Numeric(5, 2))
    avg_retention_rate          = Column(Numeric(5, 2))
    
    # Complete snapshot data
    full_statistics             = Column(JSONB)  # Complete snapshot of all statistics
    
    # Relationship - Replace backref with back_populates to prevent cascading deletes to KitsaSite
    site = relationship("KitsaSite", back_populates="statistics_snapshots", passive_deletes=True)


class SiteComplianceRecord(Base):
    """
    Records for site compliance information, certifications, and regulatory status.
    """
    __tablename__ = 'site_compliance_records'  # ✓ Plural
    __table_args__ = (
        UniqueConstraint('site_id', name='uq_site_compliance_record'),
        {'schema': 'sites'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True)
    
    # Certifications
    has_irb = Column(Boolean)
    irb_name = Column(String(255))
    irb_contact = Column(String(255))
    irb_expiration = Column(DateTime)
    
    # Regulatory inspections
    last_fda_inspection_date = Column(DateTime)
    fda_inspection_result = Column(String(100))
    fda_483_issued = Column(Boolean)
    fda_483_details = Column(JSONB)
    
    # Certifications and accreditations
    certifications = Column(JSONB)  # [{name, issue_date, expiry_date, issuer, status}]
    
    # Training records
    gcp_training_status = Column(String(50))
    gcp_training_date = Column(DateTime)
    
    # Audit history
    last_sponsor_audit_date = Column(DateTime)
    sponsor_audit_findings = Column(JSONB)
    
    # Relationship - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="compliance", uselist=False, passive_deletes=True)