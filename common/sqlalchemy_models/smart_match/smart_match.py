from sqlalchemy                             import Column, String,ForeignKey, Boolean, Integer, Numeric, UniqueConstraint, Float, ARRAY, JSON, DateTime, func, BigInteger
from sqlalchemy.dialects                    import postgresql

from common.sqlalchemy_models.base_class import Base



class SmartMatch(Base):
    __tablename__ = 'kitsa_smart_match'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'version_id', 'job_id', name='uq_kitsa_smart_match'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    nct_id                          = Column(String, nullable=False)
    version_id                      = Column(Integer, nullable=False)
    job_id                          = Column(Integer, nullable=False)

    closest_facility                = Column(String)
    smart_match_score               = Column(Integer)

    run_basic_smart_match           = Column(Boolean)
    run_interim_smart_match         = Column(Boolean)
    run_relevant_info               = Column(Boolean)    
    run_smart_match_llm_ex          = Column(Boolean)    
    run_smart_match_llm_in          = Column(Boolean)
    run_smart_match_llm_post        = Column(Boolean)    

    status_smart_match_basic        = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_interim      = Column(postgresql.JSONB, server_default='{}')
    status_relevant_info            = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_final        = Column(postgresql.JSONB, server_default='{}')

    smart_match_basic_exclusion_met = Column(Boolean)
    smart_match_interim_exclusion_met = Column(Boolean)
    smart_match_final_exclusion_met = Column(Boolean)

    current_stage_id                = Column(String)
    current_stage_status_id         = Column(String)
    workflow_initiated              = Column(Boolean)

    last_updated_user_id            = Column(String)


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchDetails(Base):
    __tablename__ = 'kitsa_smart_match_details'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'version_id', 'job_id', 'criteria_type', 'criteria_id', name='uq_kitsa_smart_match_details'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    job_id                      = Column(Integer, nullable=False)

    criteria_type               = Column(String, nullable=False)
    criteria_id                 = Column(Integer, nullable=False)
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

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchJobs(Base):
    __tablename__ = 'kitsa_smart_match_jobs'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', 'job_id', name='uq_kitsa_smart_match_jobs'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    job_id                      = Column(Integer, nullable=False)

    volunteer_list_names        = Column(ARRAY(String), server_default='{}')
    status                      = Column(String)
    patients_identified         = Column(String)
    total_patients              = Column(String)

    status_smart_match_ocr      = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_basic    = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_interim  = Column(postgresql.JSONB, server_default='{}')
    status_ehr_embed            = Column(postgresql.JSONB, server_default='{}')
    status_ehr_relevant_info    = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_llm_ex   = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_llm_in   = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_post     = Column(postgresql.JSONB, server_default='{}')
    status_smart_match_final    = Column(postgresql.JSONB, server_default='{}')
    resource_config             = Column(postgresql.JSONB, server_default='{}')

    job_owner_info              = Column(postgresql.JSONB, server_default='{}')
    created_user_id             = Column(String)
    created_timestamp           = Column(DateTime, server_default=func.now())
    last_updated_user_id        = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchRelevantInfo(Base):
    __tablename__ = 'kitsa_smart_match_relevant_info'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'version_id', 
                                       'criteria_type', 'criteria_id', 'query_id', 'relevant_info_type', 'relevant_info_display_id', 'relevant_chunk_id', 
                                       name='uq_kitsa_smart_match_relevant_info'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)

    criteria_type               = Column(String, nullable=False)
    criteria_id                 = Column(Integer, nullable=False)
    query_id                    = Column(Integer, nullable=False)
    relevant_info_type          = Column(String, nullable=False)
    relevant_info_display_id    = Column(Integer, nullable=False)
    relevant_chunk_id           = Column(Integer, nullable=False)

    embedding_model_name        = Column(String)
    knn_rank                    = Column(Integer)
    knn_score                   = Column(Float)

    last_updated_user_id        = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchStatus(Base):
    __tablename__ = 'kitsa_smart_match_status'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'version_id', 'job_id', 'stage_id', 'stage_status_id', name='uq_kitsa_smart_match_status'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    job_id                      = Column(Integer, nullable=False)

    stage_id                    = Column(String, nullable=False)
    stage_status_id             = Column(String, nullable=False)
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
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', 'volunteer_id', 'kitsa_facility_id', name='uq_kitsa_smart_match_facility'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    kitsa_facility_id           = Column(String, nullable=False)
    eligible                    = Column(Boolean)
    enrolled                    = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class LlmResults(Base):
    __tablename__ = 'kitsa_smart_match_llm_results'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', 'job_id', 'volunteer_id', 
                                       'group_id', 'subgroup_id', 'embedding_model_name', 'llm_model_name', 
                                       'criteria_type', 'criteria_id', 'query_id', 'criterion_text', name='uq_kitsa_smart_match_llm_results'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    job_id                      = Column(Integer, nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    group_id                    = Column(Integer, nullable=False)
    subgroup_id                 = Column(Integer, nullable=False)
    embedding_model_name        = Column(String, nullable=False)
    llm_model_name              = Column(String, nullable=False)

    criteria_type               = Column(String, nullable=False)
    criteria_id                 = Column(Integer, nullable=False)
    criterion_text              = Column(String, nullable=False)
    query_id                    = Column(Integer, nullable=False)

    rationale                   = Column(String)
    is_met                      = Column(String)
    details                     = Column(postgresql.JSONB, server_default='{}')

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())
    

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class SmartMatchInterimLocalCode(Base):
    __tablename__ = 'kitsa_smart_match_interim_local_code'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', 'execution_type', 'criteria_id', 'criteria_type', name='uq_kitsa_smart_match_interim_local_code'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)    
    execution_type              = Column(String, nullable=False)

    criteria_id                 = Column(Integer, nullable=False)
    criteria_type               = Column(String, nullable=False)
    criteria_heading            = Column(String)
    criteria_text               = Column(String)
    criteria_code               = Column(postgresql.JSONB, server_default='{}')

    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(String)
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    last_updated_user_id        = Column(String)



class SmartMatchInterimGlobalCode(Base):
    __tablename__ = 'kitsa_smart_match_interim_global_code'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', 'execution_type', 'criteria_id', 'criteria_type', name='uq_kitsa_smart_match_interim_global_code'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)    
    execution_type              = Column(String, nullable=False)

    criteria_id                 = Column(Integer, nullable=False)
    criteria_type               = Column(String, nullable=False)
    criteria_heading            = Column(String)
    criteria_text               = Column(String)
    criteria_code               = Column(postgresql.JSONB, server_default='{}')

    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(String)
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    last_updated_user_id        = Column(String)


class SmartMatchTrialVolunteerDetails(Base):
    __tablename__ = 'kitsa_smart_match_trial_volunteer_details'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', 'volunteer_id', name='uq_kitsa_smart_match_trial_volunteer_details'), {'schema': 'smart_match'})

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    nct_id                          = Column(String, nullable=False)
    version_id                      = Column(Integer, nullable=False)
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    notes                           = Column(String)
    tags                            = Column(ARRAY(String), server_default='{}')

    current_stage_id                = Column(String)
    current_stage_status_id         = Column(String)
    workflow_initiated              = Column(Boolean)

    last_updated_user_id            = Column(String)
