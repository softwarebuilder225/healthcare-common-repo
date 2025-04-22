from sqlalchemy import Column, Integer, String, Boolean, Float, Date, UniqueConstraint, DateTime, func, ARRAY, BigInteger

from .base import Base


class KitsaStudies(Base):
    __tablename__ = 'kitsa_trials'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', name='uq_kitsa_studies'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)

    trial_display_name          = Column(String)

    study_first_submitted_date  = Column(Date)
    start_date                  = Column(Date)
    completion_date_type        = Column(String)
    completion_date             = Column(Date)
    target_duration             = Column(String)
    study_type                  = Column(String)
    acronym                     = Column(String)
    brief_title                 = Column(String)
    official_title              = Column(String)
    overall_status              = Column(String)
    phase                       = Column(String)
    enrollment                  = Column(Integer)
    enrollment_type             = Column(String)
    source                      = Column(String)
    limitations_and_caveats     = Column(String)
    number_of_arms              = Column(Integer)
    number_of_groups            = Column(Integer)
    why_stopped                 = Column(String)
    has_expanded_access         = Column(Boolean)
    is_fda_regulated_drug       = Column(Boolean)
    is_fda_regulated_device     = Column(Boolean)
    is_unapproved_device        = Column(Boolean)
    source_class                = Column(String)
    trial_status                = Column(String)
    status                      = Column(String)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), server_default='{}')

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class KitsaSponsors(Base):
    __tablename__ = 'kitsa_trials_sponsors'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', 'name', name='uq_kitsa_trials_sponsors'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    name                        = Column(String, nullable=False)
    agency_class                = Column(String)
    lead_or_collaborator        = Column(String)

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class KitsaConditions(Base):
    __tablename__ = 'kitsa_trials_conditions'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', 'conditions', name='uq_kitsa_trials_conditions'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    conditions                  = Column(String, nullable=False)

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
