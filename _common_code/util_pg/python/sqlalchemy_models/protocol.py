import datetime
from sqlalchemy.orm         import DeclarativeBase, relationship
from sqlalchemy             import Column, String, Integer, UniqueConstraint, DateTime, func, ARRAY
from sqlalchemy.dialects    import postgresql


class Base(DeclarativeBase):
    pass


class ProtocolRepository(Base):
    __tablename__ = 'kitsa_protocol_repository'
    __table_args__ = (UniqueConstraint('id','org_id', 'nct_id','source', name='uq_kitsa_protocol_repository'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    source                      = Column(String, primary_key=True)
    tags                        = Column(ARRAY(String), default=[])
    criteria                    = Column(String)
    protocol_information        = Column(postgresql.JSONB, default={})

    brief_title                 = Column(String)
    official_title              = Column(String)
    study_phase                 = Column(String)
    brief_summaries             = Column(String)
    description                 = Column(String)
    conditions                  = Column(ARRAY(String), default=[])
    key_terms                   = Column(ARRAY(String), default=[])
    sponsors                    = Column(postgresql.JSONB, default={})
    lead_sponsor                = Column(ARRAY(postgresql.JSONB), default=[])
    facilities                  = Column(postgresql.JSONB, default={})
    interventions               = Column(postgresql.JSONB, default={})

    notes                       = Column(String)

    additional_info             = Column(postgresql.JSONB, default={})

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        result = {}
        for c in self.__table__.columns:
            value = getattr(self, c.name)
            if isinstance(value, datetime.datetime):
                value = value.isoformat()
            result[c.name] = value
        return result
    

class SponsorTrials(Base):
    __tablename__ = 'kitsa_sponsor_trials'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', name='uq_kitsa_sponsor_trials'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    trial_id                    = Column(String, primary_key=True)

    brief_title                 = Column(String)

    trial_rationale             = Column(String)
    scientific_rationale        = Column(String)
    target_demographic          = Column(String)
    endpoints                   = Column(postgresql.JSONB, default={})


    gender                      = Column(ARRAY(String), default=[])
    minimum_age                 = Column(String)
    maximum_age                 = Column(String)
    race                        = Column(ARRAY(String), default=[])
    ethnicity                   = Column(ARRAY(String), default=[])
    criteria                    = Column(String)
    
    notes                       = Column(String)
    tags                        = Column(ARRAY(String), default=[])

    trial_documentation         = Column(ARRAY(postgresql.JSONB))
    additional_info             = Column(postgresql.JSONB, default={})

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class Scenario(Base):
    __tablename__ = 'kitsa_prototol_scenario_info'
    __table_args__ = (UniqueConstraint('id', 'org_id', 'trial_id', name='uq_kitsa_scenario'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    trial_id                    = Column(String, primary_key=True)

    scenario_name               = Column(String)
    target_demographic          = Column(String)
    endpoints                   = Column(postgresql.JSONB, default={})

    gender                      = Column(ARRAY(String), default=[])
    minimum_age                 = Column(String)
    maximum_age                 = Column(String)
    race                        = Column(ARRAY(String), default=[])
    ethnicity                   = Column(ARRAY(String), default=[])
    criteria                    = Column(String)

    results                     = Column(postgresql.JSONB, default={})
    status                      = Column(postgresql.JSONB, default={})

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), default=[])

    trial_documentation         = Column(ARRAY(postgresql.JSONB))
    additional_info             = Column(postgresql.JSONB, default={})


    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class ScenarioRelevantProtocols(Base):
    __tablename__ = 'kitsa_prototol_scenario_relevant_id'
    __table_args__ = (UniqueConstraint('id', 'org_id', 'trial_id', name='uq_kitsa_scenario'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    trial_id                    = Column(String, primary_key=True)

    scenario_id                 = Column(Integer, primary_key=True)
    protocol_id                 = Column(Integer, primary_key=True)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), default=[])

    additional_info             = Column(postgresql.JSONB, default={})

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())
