from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, String, Index, ARRAY, UniqueConstraint


class Base(DeclarativeBase):
    pass


class PatientProfile(Base):
    __tablename__ = 'patient_profile'
    __table_args__ = (UniqueConstraint('patient_id', name='uq_patient_profile'), {'schema': 'tmp_crp'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    patient_id              = Column(String, primary_key=True)
    last_name               = Column(String)
    first_name              = Column(String)
    age                     = Column(String)
    gender                  = Column(String)
    address                 = Column(String)
    city                    = Column(String)
    state                   = Column(String)
    zip_code                = Column(String)
    phone_number            = Column(String)
    email                   = Column(String)
    preferred_communication = Column(String)
    race                    = Column(String)
    ethnicity               = Column(String)
    language                = Column(String)
    high_risk_status        = Column(String)
    medications             = Column(String)
    problem_icd9            = Column(ARRAY(String), server_default='{}')
    procedures              = Column(ARRAY(String), server_default='{}')
    procedures_ordered      = Column(ARRAY(String), server_default='{}')
    consult_speciality      = Column(String)
    lab_result_name         = Column(String)
    allergies               = Column(String)
    important_condition     = Column(String)
    problem_snomed          = Column(String)
    diagnosis_icd10         = Column(ARRAY(String), server_default='{}')
    last_dos                = Column(String)
    diagnosis_icd9          = Column(ARRAY(String), server_default='{}')
    reminder_message        = Column(String)
    file_name               = Column(String)


class PatientLabResult(Base):
    __tablename__ = 'patient_lab_result'
    __table_args__ = (UniqueConstraint('patient_id', 'lab_result_code', name='uq_patient_lab_result'), {'schema': 'tmp_crp'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    patient_id              = Column(String, primary_key=True)
    lab_result_code         = Column(String, primary_key=True)
    date_received           = Column(String)
    description             = Column(String)
    result_value            = Column(String)
    file_name               = Column(String)


class PatCancer(Base):
    __tablename__ = 'pat_cancer'
    __table_args__ = {'schema': 'tmp_crp'}

    id                                  = Column(Integer, primary_key=True, autoincrement=True)
    patient_count                       = Column(String)
    patient_mrn                         = Column(String)
    cancer_log_diagnosis                = Column(String)
    patient_pmsid                       = Column(String)
    patient_name                        = Column(String)
    patient_dob                         = Column(String)
    managing_provider                   = Column(String)
    cancer_log_treatment_status         = Column(String)
    cancer_log_treatment_method         = Column(String)
    cancer_log_treatment_date           = Column(String)
    cancer_log_treated_by               = Column(String)
    cancer_log_status                   = Column(String)
    cancer_log_plan_updated             = Column(String)
    cancer_log_plan_name                = Column(String)
    cancer_log_location_snomed          = Column(String)
    cancer_log_location                 = Column(String)
    cancer_log_history_updated          = Column(String)
    cancer_log_history                  = Column(String)
    cancer_log_exam                     = Column(String)
    cancer_log_entry_date               = Column(String)
    cancer_log_diagnosis_snomed         = Column(String)
    cancer_log_diagnosis_date           = Column(String)
    cancer_log_biopsy_date              = Column(String)
    cancer_log_behavior                 = Column(String)


class PatDemographics(Base):
    __tablename__ = 'pat_demographics'
    __table_args__ = {'schema': 'tmp_crp'}

    id                                  = Column(Integer, primary_key=True, autoincrement=True)
    patient_mrn                         = Column(String)
    patient_deceased                    = Column(String)
    patient_city                        = Column(String)
    established_patient                 = Column(String)
    insurance_group                     = Column(String)
    insurance_plan_name                 = Column(String)
    insurance_policy                    = Column(String)
    insurance_policy_holder             = Column(String)
    last_portal_log_in                  = Column(String)
    ok_to_leave_message                 = Column(String)
    patient_gender_identity             = Column(String)
    patient_sexual_orientation          = Column(String)
    patient_address_line_2              = Column(String)
    patient_address_line_1              = Column(String)
    patient_dob                         = Column(String)
    patient_email_address               = Column(String)
    patient_emergency_contact_name      = Column(String)
    patient_emergency_contact_phone     = Column(String)
    patient_employer                    = Column(String)
    patient_ethnic_group                = Column(String)
    patient_gender                      = Column(String)
    patient_first_name                  = Column(String)
    patient_home_phone                  = Column(String)
    patient_insurance                   = Column(String)
    patient_language                    = Column(String)
    patient_last_name                   = Column(String)
    patient_last_service_date           = Column(String)
    patient_marital_status              = Column(String)
    patient_mobile_phone                = Column(String)
    patient_middle_name                 = Column(String)
    patient_name                        = Column(String)
    patient_opt_in_email_notifications  = Column(String)
    patient_pmsid                       = Column(String)
    patient_portal_enabled              = Column(String)
    patient_preferred_contact_method    = Column(String)
    patient_preferred_phone             = Column(String)
    patient_preferred_pronoun           = Column(String)
    patient_primary_care_provider       = Column(String)
    patient_primary_provider            = Column(String)
    patient_race                        = Column(String)
    restricted_chart                    = Column(String)
    patient_referring_provider          = Column(String)
    patient_state                       = Column(String)
    patient_work_phone                  = Column(String)
    patient_zip_code                    = Column(String)
    pharmacy_name                       = Column(String)
    relationship_to_policy_holder       = Column(String)
    patient_count                       = Column(String)


class PatMedHistory(Base):
    __tablename__ = 'pat_med_history'
    __table_args__ = {'schema': 'tmp_crp'}

    id                                  = Column(Integer, primary_key=True, autoincrement=True)
    caffeine_use                        = Column(String)
    exercise_status                     = Column(String)
    fh_melanoma                         = Column(String)
    fh_melanoma_brother                 = Column(String)
    fh_melanoma_aunt                    = Column(String)
    fh_melanoma_daughter                = Column(String)
    fh_melanoma_granddaughter           = Column(String)
    fh_melanoma_father                  = Column(String)
    fh_melanoma_grandfather             = Column(String)
    fh_melanoma_grandmother             = Column(String)
    fh_melanoma_grandson                = Column(String)
    fh_melanoma_mother                  = Column(String)
    fh_melanoma_nephew                  = Column(String)
    fh_melanoma_niece                   = Column(String)
    fh_melanoma_none                    = Column(String)
    fh_melanoma_other                   = Column(String)
    fh_melanoma_sister                  = Column(String)
    fh_melanoma_son                     = Column(String)
    fh_melanoma_uncle                   = Column(String)
    occupation_workplace                = Column(String)
    past_medical_history                = Column(String)
    past_surgeries                      = Column(String)
    patient_dob                         = Column(String)
    patient_mrn                         = Column(String)
    patient_pmsid                       = Column(String)
    patient_name                        = Column(String)
    skin_disease_history                = Column(String)
    smoking_status                      = Column(String)
    social_history_details              = Column(String)
    patient_count                       = Column(String)


class PatPathology(Base):
    __tablename__ = 'pat_pathology'
    __table_args__ = {'schema': 'tmp_crp'}

    id                                  = Column(Integer, primary_key=True, autoincrement=True)
    patient_name                        = Column(String)
    patient_mrn                         = Column(String)
    patient_dob                         = Column(String)
    patient_gender                      = Column(String)
    result_procedure_name               = Column(String)
    result_name                         = Column(String)
    result_comments                     = Column(String)
    result_body_location                = Column(String)
    result_ddx                          = Column(String)
    result_notes                        = Column(String)
    result_status                       = Column(String)
    result_entry_date                   = Column(String)
    result_plan                         = Column(String)
    result_flag                         = Column(String)
    result_workflow                     = Column(String)
    result_plan_override                = Column(String)
    result_notification_user            = Column(String)
    result_notification_type            = Column(String)
    result_notification_datetime        = Column(String)
    result_facility                     = Column(String)
    result_action_override              = Column(String)
    result_action                       = Column(String)
    patient_zip_code                    = Column(String)
    patient_state                       = Column(String)
    patient_pmsid                       = Column(String)
    patient_city                        = Column(String)
    patient_address_line_2              = Column(String)
    patient_address_line_1              = Column(String)
    result_created_date                 = Column(String)


class PatRx(Base):
    __tablename__ = 'pat_rx'
    __table_args__ = {'schema': 'tmp_crp'}

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    medication_count        = Column(String)
    patient_mrn             = Column(String)
    written_on_date         = Column(String)
    medication_name         = Column(String)
    medication_status       = Column(String)
    dose                    = Column(String)
    facility                = Column(String)
    dose_form               = Column(String)
    frequency               = Column(String)
    medication_type         = Column(String)
    package_size            = Column(String)
    patient_dob             = Column(String)
    patient_name            = Column(String)
    patient_pmsid           = Column(String)
    prescriber              = Column(String)
    quantity                = Column(String)
    quantity_units          = Column(String)
    refills                 = Column(String)
    route                   = Column(String)
    rx_id                   = Column(String)
    sig                     = Column(String)
    strength_units          = Column(String)
    strength                = Column(String)


class PatDxV1(Base):
    __tablename__ = 'pat_dx_v1'
    __table_args__ = {'schema': 'tmp_crp'}

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    patient_count           = Column(String)
    procedure_count         = Column(String)
    patient_mrn             = Column(String)
    cpt                     = Column(String)
    icd_10                  = Column(String)
    diagnosis_name          = Column(String)
    bmi                     = Column(String)
    bsa                     = Column(String)
    code_order              = Column(String)
    cpt_category            = Column(String)
    cpt_product             = Column(String)
    cpt_unit                = Column(String)
    cpt_product_description = Column(String)
    finalized_by            = Column(String)
    finalized_date          = Column(String)
    follow_up_plan          = Column(String)


class PatDxV2(Base):
    __tablename__ = 'pat_dx_v2'
    __table_args__ = {'schema': 'tmp_crp'}

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    patient_count           = Column(String)
    patient_name            = Column(String)
    patient_mrn             = Column(String)
    patient_dob             = Column(String)
    patient_pmsid           = Column(String)
    problem_list_entry_date = Column(String)
    problem_list_name       = Column(String)
    procedure_log_type      = Column(String)