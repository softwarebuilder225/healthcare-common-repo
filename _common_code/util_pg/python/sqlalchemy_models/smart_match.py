from sqlalchemy.orm                         import DeclarativeBase
from sqlalchemy                             import Column, String, Index, Boolean, Integer, Numeric, ForeignKey, UniqueConstraint, Float, ARRAY, JSON, DateTime, func
from sqlalchemy_models.my_volunteers        import MyVolunteers
from sqlalchemy.dialects                    import postgresql


class Base(DeclarativeBase):
    pass


class SmartMatch(Base):
    __tablename__ = 'kitsa_smart_match'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'eligibility_version_id', 'job_id', name='uq_kitsa_smart_match'), {'schema': 'kitsa'})

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    org_id                          = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                    = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    nct_id                          = Column(String, primary_key=True)
    eligibility_version_id          = Column(Integer, primary_key=True)
    job_id                          = Column(Integer, primary_key=True)
    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime, server_default=func.now(), onupdate=func.now())
    closest_facility                = Column(String)
    smart_match_score               = Column(Integer)
    run_basic_smart_match           = Column(Boolean)
    run_interim_smart_match         = Column(Boolean)
    run_relevant_notes              = Column(Boolean)    
    run_smart_match_llm             = Column(Boolean)    
    run_smart_match_llm_post        = Column(Boolean)    
    status_smart_match_basic        = Column(String)
    smart_match_basic_exclusion_met = Column(Boolean)
    status_smart_match_interim      = Column(String)
    smart_match_interim_exclusion_met = Column(Boolean)
    status_smart_match_final        = Column(String)
    smart_match_final_exclusion_met = Column(Boolean)
    current_stage_id                = Column(String)
    current_stage_status_id         = Column(String)
    workflow_initiated              = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchDetails(Base):
    __tablename__ = 'kitsa_smart_match_details'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'eligibility_version_id', 'job_id', 'criteria_type', 'criteria_id', name='uq_kitsa_smart_match_details'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(SmartMatch.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(SmartMatch.volunteer_id), primary_key=True)
    nct_id                      = Column(String, ForeignKey(SmartMatch.nct_id), primary_key=True)
    eligibility_version_id      = Column(Integer, ForeignKey(SmartMatch.eligibility_version_id), primary_key=True)
    job_id                      = Column(Integer, ForeignKey(SmartMatch.job_id), primary_key=True)
    criteria_type               = Column(String, primary_key=True)
    criteria_id                 = Column(Integer, primary_key=True)
    criteria_weight             = Column(Float)
    criteria_text               = Column(String)
    match                       = Column(String)
    match_reference             = Column(String)
    match_detail                = Column(ARRAY(String), server_default='{}')
    exclusion_met               = Column(Boolean)
    verified                    = Column(String)
    notes                       = Column(String)
    rating                      = Column(Integer)
    feedback                    = Column(String)
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchJobs(Base):
    __tablename__ = 'kitsa_smart_match_jobs'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'eligibility_version_id', 'job_id', name='uq_kitsa_smart_match_jobs'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    eligibility_version_id      = Column(Integer, primary_key=True)
    job_id                      = Column(Integer, primary_key=True)
    created_user_id             = Column(String)
    created_timestamp           = Column(DateTime, server_default=func.now())
    status                      = Column(String)
    patients_identified         = Column(String)
    total_patients              = Column(String)
    status_ehr_embed            = Column(postgresql.JSONB, server_default='{}')
    status_ehr_relevant_info    = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_basic    = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_interim  = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_llm      = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_post     = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_final    = Column(postgresql.JSONB, server_default='{}')
    job_owner_info              = Column(postgresql.JSONB, server_default='{}')
    volunteer_list_names        = Column(ARRAY(String), server_default='{}')
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchRelevantInfo(Base):
    __tablename__ = 'kitsa_smart_match_relevant_info'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'eligibility_version_id', 
                                       'criteria_type', 'criteria_id', 'query_id', 'relevant_info_type', 'relevant_info_display_id', 'relevant_chunk_id', 
                                       name='uq_kitsa_smart_match_relevant_info'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    eligibility_version_id      = Column(Integer, primary_key=True)
    criteria_type               = Column(String, primary_key=True)
    criteria_id                 = Column(Integer, primary_key=True)
    query_id                    = Column(Integer, primary_key=True)
    relevant_info_type          = Column(String, primary_key=True)
    relevant_info_display_id    = Column(Integer, primary_key=True)
    relevant_chunk_id           = Column(Integer, primary_key=True)
    embedding_model_name        = Column(String)
    knn_rank                    = Column(Integer)
    knn_score                   = Column(Float)
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchStatus(Base):
    __tablename__ = 'kitsa_smart_match_status'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'eligibility_version_id', 'job_id', 'stage_id', 'stage_status_id', name='uq_kitsa_smart_match_status'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    eligibility_version_id      = Column(Integer, primary_key=True)
    job_id                      = Column(Integer, primary_key=True)
    stage_id                    = Column(String, primary_key=True)
    stage_status_id             = Column(String, primary_key=True)
    stage_order                 = Column(Integer)
    stage_title                 = Column(String)
    stage_status_order          = Column(Integer)
    stage_status_title          = Column(String)
    stage_status_type           = Column(String)
    init_stage_status           = Column(Boolean)
    exit_stage_status           = Column(Boolean)
    current_stage               = Column(Boolean)
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class SmartMatchFacility(Base):
    __tablename__ = 'kitsa_smart_match_facility'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'eligibility_version_id', 'volunteer_id', 'facility_name_id', name='uq_kitsa_smart_match_facility'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    eligibility_version_id      = Column(Integer, primary_key=True)
    volunteer_id                = Column(String, primary_key=True)
    facility_name_id            = Column(String, primary_key=True)
    eligible                    = Column(Boolean)
    enrolled                    = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class LlmResults(Base):
    __tablename__ = 'kitsa_llm_results'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', 'job_id', 'volunteer_id', 
                                       'group_id', 'subgroup_id', 'embedding_model_name', 'llm_model_name', 'criteria_type', 'criteria_id', 'query_id', 'criterion_text', name='uq_kitsa_llm_results'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    job_id                      = Column(Integer, primary_key=True)
    volunteer_id                = Column(String, primary_key=True)
    group_id                    = Column(Integer, primary_key=True)
    subgroup_id                 = Column(Integer, primary_key=True)
    embedding_model_name        = Column(String, primary_key=True)
    llm_model_name              = Column(String, primary_key=True)
    criteria_type               = Column(String, primary_key=True)
    criteria_id                 = Column(Integer, primary_key=True)
    query_id                    = Column(Integer, primary_key=True)
    criterion_text              = Column(String, primary_key=True)
    rationale                   = Column(String)
    is_met                      = Column(String)
    details                     = Column(postgresql.JSONB, server_default='{}')
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())
    

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class SmartMatchInterimCode(Base):
    __tablename__ = 'kitsa_sm_interim_code'

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)    
    criteria_id                 = Column(Integer, primary_key=True)
    criteria_type               = Column(String)
    criteria_heading            = Column(String)
    criteria_text               = Column(String)
    criteria_code               = Column(JSON)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())
