from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, ARRAY, text
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects    import postgresql
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class  import Base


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
    site_id                     = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False, unique=True)
    
    # Trial statistics  
    active_trials_count         = Column(Integer, default=0)
    recruiting_trials_count     = Column(Integer, default=0)
    completed_trials_count      = Column(Integer, default=0)
    total_trials_count          = Column(Integer, default=0)

    # Sponsor statistics    
    unique_sponsors_count       = Column(Integer, default=0)
    all_sponsors                = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    top_sponsors_manual         = Column(postgresql.JSONB, server_default='{}')  # List of {sponsor_id, sponsor_name, trial_count}

    # Condition statistics  
    unique_conditions_count     = Column(Integer, default=0)
    all_conditions              = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    top_conditions_manual       = Column(postgresql.JSONB, server_default='{}')  # List of {condition_name, trial_count}

    # Performance metrics   
    total_patients              = Column(Integer, default=0)
    total_patients_manual       = Column(Integer, default=0)
    total_enrolled_patients     = Column(Integer, default=0)
    total_screened_patients     = Column(Integer, default=0)

    avg_enrollment_rate         = Column(Numeric(10, 2))          # Average patients enrolled per month
    avg_screening_failure_rate  = Column(Numeric(5, 2))           # Percentage
    avg_retention_rate          = Column(Numeric(5, 2))           # Percentage
    
    # Recruitment status summary
    recruitment_status_summary  = Column(postgresql.JSONB, server_default='{}')  # {'active': count, 'completed': count, etc.}
    
    # Time-based metrics
    first_trial_date            = Column(DateTime)
    last_trial_date             = Column(DateTime)
    
    # Relationship - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="statistics", uselist=False, passive_deletes=True)