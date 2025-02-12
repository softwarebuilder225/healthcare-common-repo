from sqlalchemy.orm         import DeclarativeBase, relationship
from sqlalchemy             import Column, String, Index, Boolean, Integer, Numeric, ForeignKey, UniqueConstraint, ARRAY, JSON, Float, DateTime, func
from sqlalchemy.dialects    import postgresql


class Base(DeclarativeBase):
    pass


class MyTrials(Base):
    __tablename__ = 'kitsa_my_trials'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', name='uq_kitsa_my_trials_org_nct'), {'schema': 'kitsa'})

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    org_id                          = Column(String, primary_key=True)
    nct_id                          = Column(String, primary_key=True)
    trial_source                    = Column(String)
    brief_title                     = Column(String)
    active_eligibility_version_id   = Column(Integer)
    conditions                      = Column(ARRAY(String), default=[])
    all_keywords                    = Column(ARRAY(String), default=[])
    enrollment_target               = Column(Integer)
    enrollment_target_original      = Column(Integer)
    enrollment_achieved             = Column(Integer)
    eligible_patients               = Column(Integer)
    lead_sponsor                    = Column(String)
    sponsors                        = Column(ARRAY(postgresql.JSONB))
    facility_dashboard              =  Column(ARRAY(String), default=[])
    trial_status                    = Column(String)
    status                          = Column(String)
    notes                           = Column(String)
    tags                            = Column(ARRAY(String), default=[])
    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime, server_default=func.now(), onupdate=func.now())
    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyTrialsEligibilities(Base):
    __tablename__ = 'kitsa_my_trials_eligibilities'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', name='uq_kitsa_my_trials_eligibilities_org_nct_version'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyTrials.org_id), primary_key=True)
    nct_id                      = Column(String, ForeignKey(MyTrials.nct_id), primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    version_name                = Column(String)
    processed                   = Column(Boolean)
    original                    = Column(Boolean)
    gender                      = Column(String)
    criteria                    = Column(String)
    minimum_age                 = Column(String)
    maximum_age                 = Column(String)
    healthy_volunteers          = Column(String)
    population                  = Column(String)
    gender_description          = Column(String)
    gender_based                = Column(String)
    adult                       = Column(String)
    child                       = Column(String)
    older_adult                 = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class MyTrialsEligibilitiesSplit(Base):
    __tablename__ = 'kitsa_my_trials_eligibilities_split'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', 'criteria_type', 'criteria_id', name='uq_kitsa_my_trials_eligibilities_split'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyTrialsEligibilities.org_id), primary_key=True)
    nct_id                      = Column(String, ForeignKey(MyTrialsEligibilities.nct_id), primary_key=True)
    version_id                  = Column(Integer, ForeignKey(MyTrialsEligibilities.version_id), primary_key=True)
    criteria_type               = Column(String, primary_key=True)
    criteria_id                 = Column(Integer, primary_key=True)
    criteria_text               = Column(String)
    criteria_weight             = Column(Float)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyTrialsFacilities(Base):
    __tablename__ = 'kitsa_my_trials_facilities'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'facility_name_id', name='uq_kitsa_my_trials_facilities'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyTrials.org_id), primary_key=True)
    nct_id                      = Column(String, ForeignKey(MyTrials.nct_id), primary_key=True)
    facility_name_id            = Column(String, primary_key=True)
    name                        = Column(String)
    address1                    = Column(String)
    address2                    = Column(String)
    city                        = Column(String)
    state                       = Column(String)
    zip                         = Column(String)
    country                     = Column(String)
    latitude                    = Column(Float)
    longitude                   = Column(Float)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyTrialsFacilityInvestigators(Base):
    __tablename__ = 'kitsa_my_trials_facility_investigators'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'facility_name_id', 'role', 'name', name='uq_kitsa_my_trials_facility_investigators'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyTrials.org_id), primary_key=True)
    nct_id                      = Column(String, ForeignKey(MyTrials.nct_id), primary_key=True)
    facility_id                 = Column(String)
    facility_name_id            = Column(String, primary_key=True)
    role                        = Column(String, primary_key=True)
    name                        = Column(String, primary_key=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyTrialsFacilityContacts(Base):
    __tablename__ = 'kitsa_my_trials_facility_contacts'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'facility_name_id', 'contact_type', 'name', name='uq_kitsa_my_trials_facility_contacts'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyTrials.org_id), primary_key=True)
    nct_id                      = Column(String, ForeignKey(MyTrials.nct_id), primary_key=True)
    facility_id                 = Column(String)
    facility_name_id            = Column(String, primary_key=True)
    contact_type                = Column(String, primary_key=True)
    name                        = Column(String, primary_key=True)
    email                       = Column(String)
    phone                       = Column(String)
    phone_extension             = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyTrialsCentralContacts(Base):
    __tablename__ = 'kitsa_my_trials_central_contacts'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'contact_type', 'name', name='uq_kitsa_my_trials_central_contacts'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyTrials.org_id), primary_key=True)
    nct_id                      = Column(String, ForeignKey(MyTrials.nct_id), primary_key=True)
    contact_type                = Column(String, primary_key=True)
    name                        = Column(String, primary_key=True)
    email                       = Column(String)
    phone                       = Column(String)
    phone_extension             = Column(String)
    role                        = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
