from sqlalchemy import Column, Integer, String, Index, ARRAY, Boolean, Float, Date
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import ARRAY

from common.sqlalchemy_models.base_class import Base


class TrialFinderDashboard(Base):
    __tablename__ = 'kitsa_trial_finder_dashboard'
    __table_args__ = {'schema': 'kitsa'}

    nct_id              = Column(String, primary_key=True)
    brief_title         = Column(String)
    study_type          = Column(String)
    phase               = Column(String)
    start_date          = Column(Date)
    overall_status      = Column(String)
    lead_sponsor        = Column(String)
    conditions          = Column(ARRAY(String), server_default='{}')
    trial_identifier    = Column(ARRAY(String), server_default='{}')
    facility_dashboard  = Column(ARRAY(String), server_default='{}')
    facility_countries  = Column(ARRAY(String), server_default='{}')
    sponsors            = Column(ARRAY(String), server_default='{}')
    facilities          = Column(ARRAY(String), server_default='{}')
    interventions       = Column(ARRAY(String), server_default='{}')
    keywords            = Column(ARRAY(String), server_default='{}')
    gender              = Column(String)
    adult               = Column(Boolean)
    child               = Column(Boolean)
    older_adult         = Column(Boolean)