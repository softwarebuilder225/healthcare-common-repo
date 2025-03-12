from sqlalchemy.orm         import DeclarativeBase
from sqlalchemy             import Column, String, Index, Boolean, Integer, Numeric, ForeignKey, UniqueConstraint, ARRAY, JSON, BigInteger, DateTime, func, Float
from sqlalchemy.dialects    import postgresql


class Base(DeclarativeBase):
    pass


class MyVolunteers(Base):
    __tablename__ = 'kitsa_my_volunteers'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', name='uq_kitsa_my_volunteers_org_id_volunteer_id'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    volunteer_id                = Column(String, primary_key=True)
    name                        = Column(postgresql.JSONB, default={})
    gender                      = Column(String)
    birth_date                  = Column(String)
    age                         = Column(Integer)
    deceased                    = Column(String)
    display_demographic_details = Column(postgresql.JSONB, default={})
    volunteer_status            = Column(String)
    display_smart_match_status  = Column(postgresql.JSONB, default={})
    display_enrollment_status   = Column(postgresql.JSONB, default={})
    key_trial                   = Column(String)
    notes                       = Column(String)
    observations                = Column(ARRAY(postgresql.JSONB), default=[])
    additional_info             = Column(postgresql.JSONB, default={})
    last_seen_datetime          = Column(DateTime)
    closest_facility            = Column(Float)
    all_assigned_trials         = Column(ARRAY(String), default=[])
    volunteer_list_names        = Column(ARRAY(String), default=[])
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyVolunteersAddress(Base):
    __tablename__ = 'kitsa_my_volunteers_address'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'address_type', name='uq_kitsa_my_volunteers_address'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    address_type                = Column(String, primary_key=True)
    facility_name_id            = Column(String)
    line                        = Column(ARRAY(String), default=[])
    city                        = Column(String)
    district                    = Column(String)
    state                       = Column(String)
    postal_code                 = Column(String)
    country_value               = Column(String)
    country_label               = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyVolunteersNotes(Base):
    __tablename__ = 'kitsa_my_volunteers_notes'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'clinical_notes_display_id', name='uq_kitsa_my_volunteers_notes'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    clinical_notes_id           = Column(String)
    clinical_notes_display_id   = Column(Integer, primary_key=True)
    clinical_notes_type         = Column(String)
    clinical_notes_date         = Column(String)
    clinical_notes_text         = Column(String)
    clinical_notes_text_hash    = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class EnrollmentStatus(Base):
    __tablename__ = 'kitsa_enrollment_status'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'stage_id', 'stage_status_id', name='uq_kitsa_enrollment_status'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    eligibility_version_id      = Column(Integer)
    job_id                      = Column(Integer)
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


class MyVolunteersActivity(Base):
    __tablename__ = 'kitsa_my_volunteers_activity'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'activity_id', 'activity_type', 'activity_detail', name='uq_kitsa_my_volunteers_activity'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    nct_id                      = Column(String, primary_key=True)
    activity_id                 = Column(BigInteger, primary_key=True)
    activity_type               = Column(String, primary_key=True)
    activity_detail             = Column(postgresql.JSONB, default={}, primary_key=True)

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class MyVolunteersLabResults(Base):
    __tablename__ = 'kitsa_my_volunteers_lab_results'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'lb_id', name='uq_kitsa_my_volunteers_lab_results'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    lb_id                   = Column(String, primary_key=True)
    lb_code                 = Column(String)
    lb_name                 = Column(String)
    lb_start_date           = Column(DateTime)
    lb_end_date             = Column(DateTime)

    lb_result_value         = Column(String)
    lb_result_unit          = Column(String)
    lb_status               = Column(String)  # normal, abnormal, critical

    lb_ref_range            = Column(String)
    lb_ref_range_low        = Column(String)
    lb_ref_range_high       = Column(String)
    lb_severity             = Column(String)

    lb_type                 = Column(String)
    lb_provider             = Column(String)
    lb_other_info           = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class MyVolunteersMedicalHistory(Base):
    __tablename__ = 'kitsa_my_volunteers_medical_history'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'mh_id', name='uq_kitsa_my_volunteers_medical_history'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    mh_id                   = Column(String, primary_key=True)
    mh_code                 = Column(String)
    mh_name                 = Column(String)
    mh_start_date           = Column(DateTime)
    mh_end_date             = Column(DateTime, nullable=True)

    mh_status               = Column(String)  # active, resolved, ongoing
    mh_severity             = Column(String)

    mh_other_info           = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

class MyVolunteersPathologyReport(Base):
    __tablename__ = 'kitsa_my_volunteers_pathology_report'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'par_id', name='uq_kitsa_my_volunteers_pathology_report'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    par_id                  = Column(String, primary_key=True)
    par_code                = Column(String)
    par_name                = Column(String)
    par_start_date          = Column(DateTime)
    par_end_date            = Column(DateTime)

    par_result_value        = Column(String)
    par_result_unit         = Column(String)
    par_status              = Column(String)

    par_diagnosis           = Column(String)

    par_type                = Column(String)
    par_provider            = Column(String)
    par_other_info          = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class MyVolunteersDiagnosis(Base):
    __tablename__ = 'kitsa_my_volunteers_diagnosis'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'dig_id', name='uq_kitsa_my_volunteers_diagnosis'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    dig_id                  = Column(String, primary_key=True)
    dig_code                = Column(String)  # ICD-10 or similar
    dig_name                = Column(String)
    dig_start_date          = Column(DateTime)
    dig_end_date            = Column(DateTime)

    dig_status              = Column(String)  # active, resolved, recurring

    dig_type                = Column(String)  # primary, secondary
    dig_provider            = Column(String)
    dig_other_info          = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class MyVolunteersMedications(Base):
    __tablename__ = 'kitsa_my_volunteers_medications'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'med_id', name='uq_kitsa_my_volunteers_medications'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    med_id                  = Column(String, primary_key=True)
    med_name                = Column(String)
    med_code                = Column(String)
    med_start_date          = Column(DateTime)
    med_end_date            = Column(DateTime)

    med_status              = Column(String)

    med_other_name          = Column(String)
    med_dosage              = Column(String)
    med_frequency           = Column(String)
    med_route               = Column(String)
    med_reason              = Column(String)

    med_type                = Column(String)
    med_provider            = Column(String)
    med_other_info          = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    
    
class MyVolunteersVitalSigns(Base):
    __tablename__ = 'kitsa_my_volunteers_vital_signs'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'vs_id', name='uq_kitsa_my_volunteers_vital_signs'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    vs_id                   = Column(String, primary_key=True)
    vs_name                 = Column(String)
    vs_code                 = Column(String)
    vs_start_date           = Column(DateTime)
    vs_end_date             = Column(DateTime)

    vs_result_value         = Column(String)
    vs_result_unit          = Column(String)
    vs_status               = Column(String)
    vs_severity             = Column(String)

    vs_position             = Column(String)  # sitting, standing, etc.
    vs_method               = Column(String)

    vs_type                 = Column(String)
    vs_provider             = Column(String)
    vs_other_info           = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

class MyVolunteersConditions(Base):
    __tablename__ = 'kitsa_my_volunteers_conditions'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'con_id', name='uq_kitsa_my_volunteers_conditions'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    con_id                  = Column(String, primary_key=True)
    con_code                = Column(String)
    con_name                = Column(String)
    con_start_date          = Column(DateTime)
    con_end_date            = Column(DateTime)
    
    con_status              = Column(String)  # active, resolved, recurring
    con_severity            = Column(String)

    con_type                = Column(String)
    con_other_info          = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyVolunteersProcedures(Base):
    __tablename__ = 'kitsa_my_volunteers_procedures'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'proc_id', name='uq_kitsa_my_volunteers_procedures'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    proc_id                 = Column(String, primary_key=True)
    proc_code               = Column(String)  # CPT or similar
    proc_name               = Column(String)
    proc_start_date         = Column(DateTime)
    proc_end_date           = Column(DateTime)

    proc_result_value       = Column(String)
    proc_result_unit        = Column(String)
    proc_status             = Column(String)  # completed, scheduled, cancelled
    proc_severity           = Column(String)

    proc_provider           = Column(String)
    proc_type               = Column(String)
    proc_other_info         = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

class MyVolunteersProblems(Base):
    __tablename__ = 'kitsa_my_volunteers_problems'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'prob_id', name='uq_kitsa_my_volunteers_problems'), {'schema': 'kitsa'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    org_id                  = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id            = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)

    prob_id                 = Column(String, primary_key=True)
    prob_code               = Column(String)
    prob_name               = Column(String)
    prob_start_date         = Column(DateTime)
    prob_end_date           = Column(DateTime)

    prob_status             = Column(String)  # active, resolved, chronic
    prob_severity           = Column(String)

    prob_provider           = Column(String)
    prob_type               = Column(String)
    prob_other_info         = Column(postgresql.JSONB, default={})
    notes                   = Column(String)
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class MyVolunteersDataStore(Base):
    __tablename__ = 'kitsa_my_volunteers_data_store'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'data_id', name='uq_kitsa_my_volunteers_data_store'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteers.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteers.volunteer_id), primary_key=True)
    data_id                     = Column(String, primary_key=True)
    data_date                   = Column(DateTime, server_default=func.now(), onupdate=func.now())
    upload_date                 = Column(DateTime, server_default=func.now(), onupdate=func.now())
    data_type                   = Column(ARRAY(postgresql.JSONB), default=[])
    data_location               = Column(String)
    data_description            = Column(String)
    ocr_done                    = Column(Boolean)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), default=[])

    additional_info             = Column(postgresql.JSONB, default={})

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
