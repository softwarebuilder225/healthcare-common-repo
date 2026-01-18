from sqlalchemy import Column, Integer, String, Index, ARRAY, Boolean, Float, Date, DateTime, BigInteger
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import ARRAY

from common.sqlalchemy_models.base_class import Base


class TrialFinderDashboard(Base):
    """
    Materialized view for trial finder dashboard.
    Note: PostgreSQL materialized views don't preserve NOT NULL constraints,
    so we override Base class audit columns to be nullable=True.
    """
    __tablename__ = 'kitsa_trial_finder_dashboard'
    __table_args__ = {'schema': 'kitsa'}

    # Primary key - nullable=True because materialized views don't enforce NOT NULL
    nct_id              = Column(String, primary_key=True, nullable=True)
    
    # Basic trial information
    brief_title         = Column(String, nullable=True)
    study_type          = Column(String, nullable=True)
    phase               = Column(String, nullable=True)
    start_date          = Column(Date, nullable=True)
    overall_status      = Column(String, nullable=True)
    lead_sponsor        = Column(String, nullable=True)
    
    # Array columns (PostgreSQL represents these as varchar[] or text[] in database)
    conditions          = Column(ARRAY(String), server_default='{}', nullable=True)
    trial_identifier    = Column(ARRAY(String), server_default='{}', nullable=True)
    facility_dashboard  = Column(ARRAY(String), server_default='{}', nullable=True)
    facility_countries  = Column(ARRAY(String), server_default='{}', nullable=True)
    sponsors            = Column(ARRAY(String), server_default='{}', nullable=True)
    facilities          = Column(ARRAY(String), server_default='{}', nullable=True)
    interventions       = Column(ARRAY(String), server_default='{}', nullable=True)
    keywords            = Column(ARRAY(String), server_default='{}', nullable=True)
    
    # Eligibility criteria
    gender              = Column(String, nullable=True)
    adult               = Column(Boolean, nullable=True)
    child               = Column(Boolean, nullable=True)
    older_adult         = Column(Boolean, nullable=True)
    
    # Override Base class audit columns to be nullable for materialized views
    # (Base defines these as nullable=False, but materialized views can't enforce that)
    created_at          = Column(DateTime(timezone=True), nullable=True, default=None)
    created_by          = Column(BigInteger, nullable=True, default=None)
    updated_at          = Column(DateTime(timezone=True), nullable=True, default=None)
    updated_by          = Column(BigInteger, nullable=True, default=None)