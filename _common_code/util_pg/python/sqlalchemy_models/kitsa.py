from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, String, Boolean, Float, Date, UniqueConstraint, DateTime, func, ARRAY


class Base(DeclarativeBase):
    pass


class KitsaStudies(Base):
    __tablename__ = 'kitsa_studies'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', name='uq_kitsa_studies'), {'schema': 'kitsa'})

    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    version_name                = Column(String)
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


class KitsaEligibilities(Base):
    __tablename__ = 'kitsa_eligibilities'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', name='uq_kitsa_eligibilities'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    gender                      = Column(String)
    criteria                    = Column(String)
    minimum_age                 = Column(String)
    maximum_age                 = Column(String)
    healthy_volunteers          = Column(Boolean)
    population                  = Column(String)
    gender_description          = Column(String)
    gender_based                = Column(Boolean)
    adult                       = Column(Boolean)
    child                       = Column(Boolean)
    older_adult                 = Column(Boolean)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class KitsaSponsors(Base):
    __tablename__ = 'kitsa_sponsors'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', 'name', name='uq_kitsa_sponsors'), {'schema': 'kitsa'})

    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    name                        = Column(String, primary_key=True)
    agency_class                = Column(String)
    lead_or_collaborator        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class KitsaConditions(Base):
    __tablename__ = 'kitsa_conditions'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', 'conditions', name='uq_kitsa_conditions'), {'schema': 'kitsa'})

    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    conditions                  = Column(String, primary_key=True)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
