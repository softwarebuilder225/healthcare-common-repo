import datetime
from sqlalchemy.orm         import DeclarativeBase, relationship
from sqlalchemy             import Column, String, Integer, UniqueConstraint, DateTime, func, ARRAY, Float
from sqlalchemy.dialects    import postgresql


class Base(DeclarativeBase):
    pass


class ProtocolRepository(Base):
    __tablename__ = 'kitsa_protocol_repository'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id','version_id', name='uq_kitsa_protocol_repository'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    version_name                = Column(String)
    source                      = Column(String)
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

    study_phase                 = Column(String)
    brief_summaries             = Column(String)
    conditions                  = Column(ARRAY(String), default=[])
    interventions               = Column(postgresql.JSONB, default={})

    gender                      = Column(ARRAY(String), default=[])
    minimum_age                 = Column(String)
    maximum_age                 = Column(String)
    race                        = Column(ARRAY(String), default=[])
    ethnicity                   = Column(ARRAY(String), default=[])
    criteria                    = Column(String)
    
    status                      = Column(String)
    notes                       = Column(String)
    tags                        = Column(ARRAY(String), default=[])

    trial_documentation         = Column(ARRAY(postgresql.JSONB))
    additional_info             = Column(postgresql.JSONB, default={})

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class Scenario(Base):
    __tablename__ = 'kitsa_protocol_scenario_info'
    __table_args__ = (UniqueConstraint('id', 'org_id', 'trial_id', name='uq_kitsa_scenario_info'), {'schema': 'kitsa'})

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

    study_phase                 = Column(String)
    brief_summaries             = Column(String)
    conditions                  = Column(ARRAY(String), default=[])
    interventions               = Column(postgresql.JSONB, default={})

    eligible_patients_num       = Column(Integer)
    eligible_patients_perc      = Column(Float)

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
    __tablename__ = 'kitsa_protocol_scenario_relevant_id'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'scenario_id', 'protocol_id', 'protocol_version_id', name='uq_kitsa_scenario_relevant_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    trial_id                    = Column(String, primary_key=True)

    scenario_id                 = Column(Integer, primary_key=True)
    protocol_id                 = Column(Integer, primary_key=True)
    protocol_version_id         = Column(Integer, primary_key=True)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), default=[])

    additional_info             = Column(postgresql.JSONB, default={})

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())



class ProtocolGenerateCriteria(Base):
    __tablename__ = 'kitsa_protocol_generate_criteria'
    __table_args__ = ( UniqueConstraint( 'org_id', 'trial_id', 'scenario_id', 'criteria_type', 'criteria_id', 'criteria_text_uq', name='uq_kitsa_protocol_generate_criteria'), {'schema':'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, primary_key=True)
    trial_id                = Column(String, primary_key=True)
    scenario_id             = Column(Integer, primary_key=True)
    criteria_type           = Column(String, primary_key=True)
    criteria_id             = Column(Integer, primary_key=True)
    criteria_text           = Column(String)
    criteria_text_uq        = Column(String, primary_key=True)
    criteria_weight         = Column(Float)
    order                   = Column(Integer)
    status                  = Column(postgresql.JSONB, default={})
    rationale               = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    tags                    = Column(ARRAY(String), default=[])
    additional_info         = Column(postgresql.JSONB, default={})
    last_updated_user_id    = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class ProtocolCriterionAnalysis(Base):
    __tablename__ = 'kitsa_protocol_criterion_analysis'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'scenario_id', 'criteria_type', 'criteria_id', 'criteria_text_uq', 'section', name='uq_kitsa_protocol_criterion_analysis'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, primary_key=True)
    trial_id                = Column(String, primary_key=True)
    scenario_id             = Column(Integer, primary_key=True)
    criteria_type           = Column(String, primary_key=True)
    criteria_id             = Column(Integer, primary_key=True)
    criteria_text           = Column(String)
    criteria_text_uq        = Column(String, primary_key=True)
    section                 = Column(String, primary_key=True)
    result                  = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    tags                    = Column(ARRAY(String), default=[])
    additional_info         = Column(postgresql.JSONB, default={})
    last_updated_user_id    = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}