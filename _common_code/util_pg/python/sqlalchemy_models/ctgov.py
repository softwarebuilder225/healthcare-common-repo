from sqlalchemy.orm import relationship, DeclarativeBase
from sqlalchemy import Column, Integer, String, ForeignKey, Index, ARRAY, Boolean, Float, Date


class Base(DeclarativeBase):
    pass


class Studies(Base):
    __tablename__ = 'ctgov_studies'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, primary_key=True)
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

    eligibility = relationship("Eligibilities", backref="studies")
    sponsor = relationship("Sponsors", backref="studies")


class Eligibilities(Base):
    __tablename__ = 'ctgov_eligibilities'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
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


class Sponsors(Base):
    __tablename__ = 'ctgov_sponsors'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    name                        = Column(String, primary_key=True)
    agency_class                = Column(String)
    lead_or_collaborator        = Column(String)


class Conditions(Base):
    __tablename__ = 'ctgov_conditions'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    conditions                  = Column(String, primary_key=True)


class Facilities(Base):
    __tablename__ = 'ctgov_facilities'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    facility_id                 = Column(Integer, primary_key=True)
    facility_name_id            = Column(String)
    geom_id                     = Column(Integer)
    status                      = Column(String)
    name                        = Column(String)
    city                        = Column(String)
    state                       = Column(String)
    zip                         = Column(String)
    country                     = Column(String)
    latitude                    = Column(Float)
    longitude                   = Column(Float)


class BriefSummaries(Base):
    __tablename__ = 'ctgov_brief_summaries'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    brief_summaries             = Column(String)


class FacilityInvestigators(Base):
    __tablename__ = 'ctgov_facility_investigators'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    facility_id                 = Column(Integer, primary_key=True)
    facility_name_id            = Column(String, primary_key=True)
    role                        = Column(String, primary_key=True)
    name                        = Column(String, primary_key=True)


class FacilityContacts(Base):
    __tablename__ = 'ctgov_facility_contacts'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    facility_id                 = Column(Integer, primary_key=True)
    contact_type                = Column(String, primary_key=True)
    name                        = Column(String, primary_key=True)
    facility_name_id            = Column(String, primary_key=True)
    email                       = Column(String)
    phone                       = Column(String)
    phone_extension             = Column(String)


class CentralContacts(Base):
    __tablename__ = 'ctgov_central_contacts'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    contact_type                = Column(String, primary_key=True)
    name                        = Column(String, primary_key=True)
    phone                       = Column(String)
    phone_extension             = Column(String)
    email                       = Column(String)
    role                        = Column(String)


class Designs(Base):
    __tablename__ = 'ctgov_designs'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                          = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    allocation                      = Column(String)
    intervention_model              = Column(String)
    observational_model             = Column(String)
    primary_purpose                 = Column(String)
    time_perspective                = Column(String)
    masking                         = Column(String)
    masking_description             = Column(String)
    intervention_model_description  = Column(String)
    subject_masked                  = Column(Boolean)
    caregiver_masked                = Column(Boolean)
    investigator_masked             = Column(Boolean)
    outcomes_assessor_masked        = Column(Boolean)


class DesignOutcomes(Base):
    __tablename__ = 'ctgov_design_outcomes'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    design_outcome_id           = Column(Integer, primary_key=True)
    outcome_type                = Column(String)
    measure                     = Column(String)
    time_frame                  = Column(String)
    population                  = Column(String)
    description                 = Column(String)


class DesignGroups(Base):
    __tablename__ = 'ctgov_design_groups'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    design_group_id             = Column(Integer, primary_key=True)
    group_type                  = Column(String)
    title                       = Column(String)
    description                 = Column(String)


class DesignGroupInterventions(Base):
    __tablename__ = 'ctgov_design_group_interventions'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    design_group_id             = Column(Integer, primary_key=True)
    intervention_id             = Column(Integer, primary_key=True)


class BrowseConditions(Base):
    __tablename__ = 'ctgov_browse_conditions'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    additional_conditions       = Column(String, primary_key=True)


class Interventions(Base):
    __tablename__ = 'ctgov_interventions'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    intervention_id             = Column(Integer, primary_key=True)
    intervention_type           = Column(String)
    name                        = Column(String)
    description                 = Column(String)


class BrowseInterventions(Base):
    __tablename__ = 'ctgov_browse_interventions'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    additional_interventions    = Column(String, primary_key=True)


class Keywords(Base):
    __tablename__ = 'ctgov_keywords'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    keywords                    = Column(String, primary_key=True)


class IDInformation(Base):
    __tablename__ = 'ctgov_id_information'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                      = Column(String, ForeignKey("kitsa.ctgov_studies.nct_id"), primary_key=True)
    id_source                   = Column(String, primary_key=True)
    id_value                    = Column(String, primary_key=True)
    id_type                     = Column(String, primary_key=True)
    id_type_description         = Column(String, primary_key=True)
    id_link                     = Column(String)


class TrialFinderDashboard(Base):
    __tablename__ = 'kitsa_trial_finder_dashboard'
    __table_args__ = {'schema': 'kitsa'}

    nct_id              = Column(String, primary_key=True)
    brief_title         = Column(String)
    study_type          = Column(String)
    phase               = Column(String)
    lead_sponsor        = Column(String)
    conditions          = Column(ARRAY(String), server_default='{}')
    trial_identifier    = Column(ARRAY(String), server_default='{}')
    facility_dashboard  = Column(ARRAY(String), server_default='{}')
    sponsors            = Column(ARRAY(String), server_default='{}')
    facilities          = Column(ARRAY(String), server_default='{}')
    interventions       = Column(ARRAY(String), server_default='{}')
    keywords            = Column(ARRAY(String), server_default='{}')
    gender              = Column(String)
    adult               = Column(Boolean)
    child               = Column(Boolean)
    older_adult         = Column(Boolean)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}