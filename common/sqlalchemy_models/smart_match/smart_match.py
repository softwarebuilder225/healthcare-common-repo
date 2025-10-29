from sqlalchemy                             import Column, String,ForeignKey, Boolean, Integer, Text, UniqueConstraint, Float, ARRAY, DateTime, func, BigInteger
from sqlalchemy.dialects                    import postgresql
from sqlalchemy.orm import relationship
from common.sqlalchemy_models.base_class import Base


class SmartMatch(Base):
    __tablename__ = 'kitsa_smart_match'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'trial_id', 'version_id', 'job_id', name='uq_kitsa_smart_match'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)
    job_id                          = Column(Integer, nullable=False)

    closest_facility                = Column(String(255))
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

    current_stage_id                = Column(String(100))
    current_stage_status_id         = Column(String(100))
    workflow_initiated              = Column(Boolean)

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="smart_matches", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchDetails(Base):
    __tablename__ = 'kitsa_smart_match_details'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'trial_id', 'version_id', 'job_id', 'criteria_type', 'criteria_id', name='uq_kitsa_smart_match_details'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)
    job_id                          = Column(Integer, nullable=False)

    criteria_type               = Column(String(50), nullable=False)
    criteria_id                 = Column(Integer, nullable=False)
    criteria_text               = Column(Text)

    match                       = Column(String(50))
    match_reference             = Column(String(500))
    match_detail                = Column(ARRAY(String), server_default='{}')

    exclusion_met               = Column(Boolean)
    verified                    = Column(String(50))
    notes                       = Column(Text)
    rating                      = Column(Integer)
    feedback                    = Column(Text)

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="smart_match_details", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchJobs(Base):
    __tablename__ = 'kitsa_smart_match_jobs'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'version_id', 'job_id', name='uq_kitsa_smart_match_jobs'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)
    job_id                      = Column(Integer, nullable=False)

    volunteer_list_names        = Column(ARRAY(String), server_default='{}')
    status                      = Column(String(100))
    patients_identified         = Column(String(100))
    total_patients              = Column(String(100))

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
    created_user_id             = Column(String(100))
    created_timestamp           = Column(DateTime, server_default=func.now())

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="smart_match_jobs", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchRelevantInfo(Base):
    __tablename__ = 'kitsa_smart_match_relevant_info'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'trial_id', 'version_id', 
                                       'criteria_type', 'criteria_id', 'query_id', 'relevant_info_type', 'relevant_info_display_id', 'relevant_chunk_id', 
                                       name='uq_kitsa_smart_match_relevant_info'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)

    criteria_type               = Column(String(50), nullable=False)
    criteria_id                 = Column(Integer, nullable=False)
    query_id                    = Column(Integer, nullable=False)
    relevant_info_type          = Column(String(100), nullable=False)
    relevant_info_display_id    = Column(Integer, nullable=False)
    relevant_chunk_id           = Column(Integer, nullable=False)

    embedding_model_name        = Column(String(255))
    knn_rank                    = Column(Integer)
    knn_score                   = Column(Float)

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="smart_match_relevant_info", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class SmartMatchStatus(Base):
    __tablename__ = 'kitsa_smart_match_status'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'trial_id', 'version_id', 'job_id', 'stage_id', 'stage_status_id', name='uq_kitsa_smart_match_status'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)
    job_id                          = Column(Integer, nullable=False)

    stage_id                    = Column(String(100), nullable=False)
    stage_status_id             = Column(String(100), nullable=False)
    stage_order                 = Column(Integer)
    stage_title                 = Column(String(255))

    stage_status_order          = Column(Integer)
    stage_status_title          = Column(String(255))
    stage_status_type           = Column(String(100))

    init_stage_status           = Column(Boolean)
    exit_stage_status           = Column(Boolean)
    current_stage               = Column(Boolean)

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="smart_match_status", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class SmartMatchFacility(Base):
    __tablename__ = 'kitsa_smart_match_facility'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'version_id', 'volunteer_id', 'kitsa_facility_id', name='uq_kitsa_smart_match_facility'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    kitsa_facility_id           = Column(String(100), nullable=False)
    eligible                    = Column(Boolean)
    enrolled                    = Column(Boolean)

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="smart_match_facility", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class LlmResults(Base):
    __tablename__ = 'kitsa_smart_match_llm_results'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'version_id', 'job_id', 'volunteer_id', 
                                       'group_id', 'subgroup_id', 'embedding_model_name', 'llm_model_name', 
                                       'criteria_type', 'criteria_id', 'query_id', 'criterion_text', name='uq_kitsa_smart_match_llm_results'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)
    job_id                          = Column(Integer, nullable=False)
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    group_id                    = Column(Integer, nullable=False)
    subgroup_id                 = Column(Integer, nullable=False)
    embedding_model_name        = Column(String(255), nullable=False)
    llm_model_name              = Column(String(255), nullable=False)

    criteria_type               = Column(String(50), nullable=False)
    criteria_id                 = Column(Integer, nullable=False)
    criterion_text              = Column(Text, nullable=False)
    query_id                    = Column(Integer, nullable=False)

    rationale                   = Column(Text)
    is_met                      = Column(String(50))
    details                     = Column(postgresql.JSONB, server_default='{}')
    
    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="llm_results", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class SmartMatchInterimLocalCode(Base):
    __tablename__ = 'kitsa_smart_match_interim_local_code'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'version_id', 'execution_type', 'criteria_id', 'criteria_type', name='uq_kitsa_smart_match_interim_local_code'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)    
    execution_type              = Column(String(100), nullable=False)

    criteria_id                 = Column(Integer, nullable=False)
    criteria_type               = Column(String(50), nullable=False)
    criteria_heading            = Column(String(500))
    criteria_text               = Column(Text)
    criteria_code               = Column(postgresql.JSONB, server_default='{}')

    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(Text)
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="interim_local_code", passive_deletes=True)


class SmartMatchInterimGlobalCode(Base):
    __tablename__ = 'kitsa_smart_match_interim_global_code'
    __table_args__ = (UniqueConstraint('trial_id', 'version_id', 'execution_type', 'criteria_id', 'criteria_type', name='uq_kitsa_smart_match_interim_global_code'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)    
    execution_type              = Column(String(100), nullable=False)

    criteria_id                 = Column(Integer, nullable=False)
    criteria_type               = Column(String(50), nullable=False)
    criteria_heading            = Column(String(500))
    criteria_text               = Column(Text)
    criteria_code               = Column(postgresql.JSONB, server_default='{}')

    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(Text)
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="interim_global_code", passive_deletes=True)


class SmartMatchTrialVolunteerDetails(Base):
    __tablename__ = 'kitsa_smart_match_trial_volunteer_details'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'version_id', 'volunteer_id', name='uq_kitsa_smart_match_trial_volunteer_details'), {'schema': 'smart_match'})

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)
    volunteer_id                    = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    notes                           = Column(Text)
    tags                            = Column(ARRAY(String), server_default='{}')

    current_stage_id                = Column(String(100))
    current_stage_status_id         = Column(String(100))
    workflow_initiated              = Column(Boolean)

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="trial_volunteer_details", passive_deletes=True)
