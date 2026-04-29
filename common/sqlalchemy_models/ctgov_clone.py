from sqlalchemy.orm         import DeclarativeBase, relationship
from sqlalchemy             import Column, String, Text, Date, DateTime, Boolean, Integer, Numeric, Float, UniqueConstraint, Index, ForeignKey
from sqlalchemy.dialects    import postgresql


class Base(DeclarativeBase):
    pass


class Studies(Base):
    __tablename__ = 'studies'
    __table_args__ = (UniqueConstraint('nct_id', name='uq_studies_nct_id'), {'schema': 'ctgov'})

    nct_id                              = Column(String, primary_key=True)
    nlm_download_date_description       = Column(String)
    study_first_submitted_date          = Column(Date)
    results_first_submitted_date        = Column(Date)
    disposition_first_submitted_date    = Column(Date)
    last_update_submitted_date          = Column(Date)
    study_first_submitted_qc_date       = Column(Date)
    study_first_posted_date             = Column(Date)
    study_first_posted_date_type        = Column(String)
    results_first_submitted_qc_date     = Column(Date)
    results_first_posted_date           = Column(Date)
    results_first_posted_date_type      = Column(String)
    disposition_first_submitted_qc_date = Column(Date)
    disposition_first_posted_date       = Column(Date)
    disposition_first_posted_date_type  = Column(String)
    last_update_submitted_qc_date       = Column(Date)
    last_update_posted_date             = Column(Date)
    last_update_posted_date_type        = Column(String)
    start_month_year                    = Column(String)
    start_date_type                     = Column(String)
    start_date                          = Column(Date)
    verification_month_year             = Column(String)
    verification_date                   = Column(Date)
    completion_month_year               = Column(String)
    completion_date_type                = Column(String)
    completion_date                     = Column(Date)
    primary_completion_month_year       = Column(String)
    primary_completion_date_type        = Column(String)
    primary_completion_date             = Column(Date)
    target_duration                     = Column(String)
    study_type                          = Column(String)
    acronym                             = Column(String)
    baseline_population                 = Column(Text)
    brief_title                         = Column(Text)
    official_title                      = Column(Text)
    overall_status                      = Column(String)
    last_known_status                   = Column(String)
    phase                               = Column(String)
    enrollment                          = Column(Integer)
    enrollment_type                     = Column(String)
    source                              = Column(String)
    limitations_and_caveats             = Column(String)
    number_of_arms                      = Column(Integer)
    number_of_groups                    = Column(Integer)
    why_stopped                         = Column(String)
    has_expanded_access                 = Column(Boolean)
    expanded_access_type_individual     = Column(Boolean)
    expanded_access_type_intermediate   = Column(Boolean)
    expanded_access_type_treatment      = Column(Boolean)
    has_dmc                             = Column(Boolean)
    is_fda_regulated_drug               = Column(Boolean)
    is_fda_regulated_device             = Column(Boolean)
    is_unapproved_device                = Column(Boolean)
    is_ppsd                             = Column(Boolean)
    is_us_export                        = Column(Boolean)
    biospec_retention                   = Column(String)
    biospec_description                 = Column(Text)
    ipd_time_frame                      = Column(String)
    ipd_access_criteria                 = Column(String)
    ipd_url                             = Column(String)
    plan_to_share_ipd                   = Column(String)
    plan_to_share_ipd_description       = Column(String)
    created_at                          = Column(DateTime, nullable=False)
    updated_at                          = Column(DateTime, nullable=False)
    source_class                        = Column(String)
    delayed_posting                     = Column(Boolean)
    expanded_access_nctid               = Column(String)
    expanded_access_status_for_nctid    = Column(String)
    fdaaa801_violation                  = Column(Boolean)
    baseline_type_units_analyzed        = Column(String)
    patient_registry                    = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class IdInformation(Base):
    __tablename__ = 'id_information'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    id_source                   = Column(String)
    id_value                    = Column(String)
    id_type                     = Column(String)
    id_type_description         = Column(String)
    id_link                     = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Interventions(Base):
    __tablename__ = 'interventions'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    intervention_type           = Column(String)
    name                        = Column(String)
    description                 = Column(Text)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Keywords(Base):
    __tablename__ = 'keywords'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    name                        = Column(String)
    downcase_name               = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Facilities(Base):
    __tablename__ = 'facilities'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    status                      = Column(String)
    name                        = Column(String)
    city                        = Column(String)
    state                       = Column(String)
    zip                         = Column(String)
    country                     = Column(String)
    latitude                    = Column(Numeric(10, 6))
    longitude                   = Column(Numeric(10, 6))

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class FacilityContacts(Base):
    __tablename__ = 'facility_contacts'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    facility_id                 = Column(Integer, ForeignKey('ctgov.facilities.id', ondelete='CASCADE'))
    contact_type                = Column(String)
    name                        = Column(String)
    email                       = Column(String)
    phone                       = Column(String)
    phone_extension             = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Eligibilities(Base):
    __tablename__ = 'eligibilities'
    __table_args__ = (UniqueConstraint('nct_id', name='uq_eligibilities_nct_id'), {'schema': 'ctgov'})

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    sampling_method             = Column(String)
    gender                      = Column(String)
    minimum_age                 = Column(String)
    maximum_age                 = Column(String)
    healthy_volunteers          = Column(Boolean)
    population                  = Column(Text)
    criteria                    = Column(Text)
    gender_description          = Column(Text)
    gender_based                = Column(Boolean)
    adult                       = Column(Boolean)
    child                       = Column(Boolean)
    older_adult                 = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class DesignOutcomes(Base):
    __tablename__ = 'design_outcomes'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    outcome_type                = Column(String)
    measure                     = Column(Text)
    time_frame                  = Column(Text)
    population                  = Column(String)
    description                 = Column(Text)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class BriefSummaries(Base):
    __tablename__ = 'brief_summaries'
    __table_args__ = (UniqueConstraint('nct_id', name='uq_brief_summaries_nct_id'), {'schema': 'ctgov'})

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    description                 = Column(Text)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class DetailedDescriptions(Base):
    __tablename__ = 'detailed_descriptions'
    __table_args__ = (UniqueConstraint('nct_id', name='uq_detailed_descriptions_nct_id'), {'schema': 'ctgov'})

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    description                 = Column(Text)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class BrowseConditions(Base):
    __tablename__ = 'browse_conditions'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    mesh_term                   = Column(String)
    downcase_mesh_term          = Column(String)
    mesh_type                   = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Sponsors(Base):
    __tablename__ = 'sponsors'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    agency_class                = Column(String)
    lead_or_collaborator        = Column(String)
    name                        = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class CentralContacts(Base):
    __tablename__ = 'central_contacts'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    contact_type                = Column(String)
    name                        = Column(String)
    phone                       = Column(String)
    email                       = Column(String)
    phone_extension             = Column(String)
    role                        = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class BrowseInterventions(Base):
    __tablename__ = 'browse_interventions'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    mesh_term                   = Column(String)
    downcase_mesh_term          = Column(String)
    mesh_type                   = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class Conditions(Base):
    __tablename__ = 'conditions'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    name                        = Column(String)
    downcase_name               = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class DesignGroups(Base):
    __tablename__ = 'design_groups'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    group_type                  = Column(String)
    title                       = Column(String)
    description                 = Column(Text)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class DesignGroupInterventions(Base):
    __tablename__ = 'design_group_interventions'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    design_group_id             = Column(Integer, ForeignKey('ctgov.design_groups.id', ondelete='CASCADE'))
    intervention_id             = Column(Integer, ForeignKey('ctgov.interventions.id', ondelete='CASCADE'))

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class FacilityInvestigators(Base):
    __tablename__ = 'facility_investigators'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    facility_id                 = Column(Integer, ForeignKey('ctgov.facilities.id', ondelete='CASCADE'))
    role                        = Column(String)
    name                        = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class Designs(Base):
    __tablename__ = 'designs'
    __table_args__ = (UniqueConstraint('nct_id', name='uq_designs_nct_id'), {'schema': 'ctgov'})

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    allocation                  = Column(String)
    intervention_model          = Column(String)
    observational_model         = Column(String)
    primary_purpose             = Column(String)
    time_perspective            = Column(String)
    masking                     = Column(String)
    masking_description         = Column(Text)
    intervention_model_description = Column(Text)
    subject_masked              = Column(Boolean)
    caregiver_masked            = Column(Boolean)
    investigator_masked         = Column(Boolean)
    outcomes_assessor_masked    = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class ResultGroups(Base):
    __tablename__ = 'result_groups'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    ctgov_group_code            = Column(String)
    result_type                 = Column(String)
    title                       = Column(String)
    description                 = Column(Text)
    outcome_id                  = Column(Integer, ForeignKey('ctgov.outcomes.id', ondelete='CASCADE'))

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class ParticipantFlows(Base):
    __tablename__ = 'participant_flows'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    recruitment_details         = Column(Text)
    pre_assignment_details      = Column(Text)
    units_analyzed              = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class OutcomeMeasures(Base):
    __tablename__ = 'outcomes'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    outcome_type                = Column(String)
    title                       = Column(Text)
    description                 = Column(Text)
    time_frame                  = Column(Text)
    population                  = Column(Text)
    anticipated_posting_date    = Column(Date)
    anticipated_posting_month_year = Column(String)
    units                       = Column(String)
    units_analyzed              = Column(String)
    dispersion_type             = Column(String)
    param_type                  = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class OutcomeMeasurements(Base):
    __tablename__ = 'outcome_measurements'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    outcome_id                  = Column(Integer, ForeignKey('ctgov.outcomes.id', ondelete='CASCADE'))
    result_group_id             = Column(Integer, ForeignKey('ctgov.result_groups.id', ondelete='CASCADE'))
    ctgov_group_code            = Column(String)
    classification              = Column(String)
    category                    = Column(String)
    title                       = Column(String)
    description                 = Column(Text)
    units                       = Column(String)
    param_type                  = Column(String)
    param_value                 = Column(String)
    param_value_num             = Column(Numeric)
    dispersion_type             = Column(String)
    dispersion_value            = Column(String)
    dispersion_value_num        = Column(Numeric)
    dispersion_lower_limit      = Column(Numeric)
    dispersion_upper_limit      = Column(Numeric)
    explanation_of_na           = Column(Text)
    dispersion_upper_limit_raw  = Column(String)
    dispersion_lower_limit_raw  = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class ReportedEvents(Base):
    __tablename__ = 'reported_events'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    result_group_id             = Column(Integer, ForeignKey('ctgov.result_groups.id', ondelete='CASCADE'))
    ctgov_group_code            = Column(String)
    time_frame                  = Column(Text)
    event_type                  = Column(String)
    default_vocab               = Column(String)
    default_assessment          = Column(String)
    subjects_affected           = Column(Integer)
    subjects_at_risk            = Column(Integer)
    description                 = Column(Text)
    event_count                 = Column(Integer)
    organ_system                = Column(String)
    adverse_event_term          = Column(String)
    frequency_threshold         = Column(Integer)
    vocab                       = Column(String)
    assessment                  = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class OutcomeAnalyses(Base):
    __tablename__ = 'outcome_analyses'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    outcome_id                  = Column(Integer, ForeignKey('ctgov.outcomes.id', ondelete='CASCADE'))
    non_inferiority_type        = Column(String)
    non_inferiority_description = Column(Text)
    param_type                  = Column(String)
    param_value                 = Column(Numeric)
    dispersion_type             = Column(String)
    dispersion_value            = Column(Numeric)
    p_value_modifier            = Column(String)
    p_value                     = Column(Float)
    ci_n_sides                  = Column(String)
    ci_percent                  = Column(Numeric)
    ci_lower_limit              = Column(Numeric)
    ci_upper_limit              = Column(Numeric)
    ci_upper_limit_na_comment   = Column(String)
    p_value_description         = Column(String)
    method                      = Column(String)
    method_description          = Column(Text)
    estimate_description        = Column(Text)
    groups_description          = Column(Text)
    other_analysis_description  = Column(Text)
    ci_upper_limit_raw          = Column(String)
    ci_lower_limit_raw          = Column(String)
    p_value_raw                 = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class OutcomeAnalysisGroups(Base):
    __tablename__ = 'outcome_analysis_groups'
    __table_args__ = {'schema': 'ctgov'}

    id                          = Column(Integer, primary_key=True, autoincrement=False)
    nct_id                      = Column(String, ForeignKey('ctgov.studies.nct_id', ondelete='CASCADE'), nullable=False)
    outcome_analysis_id         = Column(Integer, ForeignKey('ctgov.outcome_analyses.id', ondelete='CASCADE'))
    result_group_id             = Column(Integer, ForeignKey('ctgov.result_groups.id', ondelete='CASCADE'))
    ctgov_group_code            = Column(String)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}