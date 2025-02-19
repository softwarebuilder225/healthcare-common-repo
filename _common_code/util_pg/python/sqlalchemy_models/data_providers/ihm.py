from sqlalchemy.orm import relationship, DeclarativeBase, mapped_column
from sqlalchemy import create_engine, Column, Integer, String, ForeignKey, Index


class Base(DeclarativeBase):
    pass


class PatientBMI(Base):
    __tablename__ = 'patient_bmi'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    bmi                         = mapped_column(String, primary_key=True)
    height_cm                   = mapped_column(String)
    weight_kg                   = mapped_column(String)


class PatientHospitalEncounter(Base):
    __tablename__ = 'patient_hospital_encounter'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    drg_code                    = mapped_column(String)
    disposition                 = mapped_column(String)
    disposition_code_ub82       = mapped_column(String)
    patient_status              = mapped_column(String)
    start_date                  = mapped_column(String)
    end_date                    = mapped_column(String)


class PatientInsurance(Base):
    __tablename__ = 'patient_insurance'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    sequence_number             = mapped_column(String, primary_key=True)
    group_name                  = mapped_column(String, primary_key=True)


class PatientProcedure(Base):
    __tablename__ = 'patient_procedure'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    procedure_name              = mapped_column(String, primary_key=True)
    sequence_number             = mapped_column(String, primary_key=True)
    date_performed              = mapped_column(String)
    surgeon                     = mapped_column(String)
    cpt                         = mapped_column(String)
    taxonomy_code               = mapped_column(String)
    taxonomy_code_desc          = mapped_column(String)


class PatientProfile(Base):
    __tablename__ = 'patient_profile'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    age                         = mapped_column(String)
    race_code                   = mapped_column(String)
    sex                         = mapped_column(String)
    birth_year                  = mapped_column(String)


class PatientCPT(Base):
    __tablename__ = 'patient_cpt'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    seq                         = mapped_column(String, primary_key=True)
    cpt                         = mapped_column(String, primary_key=True)
    cpt5_digit                  = mapped_column(String)
    cpt_modifier                = mapped_column(String)


class PatientDiagnosis(Base):
    __tablename__ = 'patient_diagnosis'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    diagnosis                   = mapped_column(String)
    sequence_number             = mapped_column(String, primary_key=True)


class PatientHcpcs(Base):
    __tablename__ = 'patient_hcpcs'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    hcpcs_code                  = mapped_column(String, primary_key=True)


class PatientLocation(Base):
    __tablename__ = 'patient_location'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    location_name               = mapped_column(String, primary_key=True)
    location_group              = mapped_column(String, primary_key=True)
    sequence_number             = mapped_column(String, primary_key=True)
    arrival_date                = mapped_column(String)


class PatientProviderInteraction(Base):
    __tablename__ = 'patient_provider_interaction'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    provider_role               = mapped_column(String, primary_key=True)
    provider_name               = mapped_column(String)
    taxonomy_code               = mapped_column(String)
    taxonomy_code_desc          = mapped_column(String)


class PatientTestResult(Base):
    __tablename__ = 'patient_test_result'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    test_name                   = mapped_column(String, primary_key=True)
    name                        = mapped_column(String)
    results                     = mapped_column(String)
    units                       = mapped_column(String)
    normal_range                = mapped_column(String)
    test_code                   = mapped_column(String)
    collection_time             = mapped_column(String, primary_key=True)
    received_time               = mapped_column(String, primary_key=True)
    result_time                 = mapped_column(String, primary_key=True)
    provider_name               = mapped_column(String)
    taxonomy_code               = mapped_column(String)
    taxonomy_code_desc          = mapped_column(String)


class PatientVitalSigns(Base):
    __tablename__ = 'patient_vital_signs'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    mnemonic                    = mapped_column(String, primary_key=True)
    value                       = mapped_column(String)
    group_name                  = mapped_column(String)
    date_given                  = mapped_column(String, primary_key=True)


class PatientDrug(Base):
    __tablename__ = 'patient_drug'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    ndc_number                  = mapped_column(String)
    mnemonic                    = mapped_column(String, primary_key=True)
    route                       = mapped_column(String)
    meds                        = mapped_column(String, primary_key=True)
    doses                       = mapped_column(String)
    units                       = mapped_column(String)
    start_date                  = mapped_column(String, primary_key=True)
    date_given                  = mapped_column(String, primary_key=True)
    provider_name               = mapped_column(String, primary_key=True)
    taxonomy_code               = mapped_column(String)
    taxonomy_code_desc          = mapped_column(String)


class PatientNote(Base):
    __tablename__ = 'patient_note'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    encounter_guid              = mapped_column(String, primary_key=True)
    patient_guid                = mapped_column(String, primary_key=True)
    note_type                   = mapped_column(String, primary_key=True)
    start_date                  = mapped_column(String)
    document_id                 = mapped_column(String, primary_key=True)
    notes_deid                  = mapped_column(String)


class TempPatientNote(Base):
    __tablename__ = 'temp_patient_note'
    __table_args__ = {'schema': 'ihm'}

    id                          = mapped_column(Integer, autoincrement=True, primary_key=True)
    hospital_guid               = mapped_column(String)
    encounter_guid              = mapped_column(String)
    patient_guid                = mapped_column(String)
    note_type                   = mapped_column(String)
    start_date                  = mapped_column(String)
    document_id                 = mapped_column(String)
    notes_deid                  = mapped_column(String)


class HospitalFacilityNameId(Base):
    __tablename__ = 'hospital_facility_name_id'
    __table_args__ = {'schema': 'ihm'}

    hospital_guid               = mapped_column(String, primary_key=True)
    facility_name_id            = mapped_column(String, primary_key=True)


Index('idx_patient_bmi', PatientBMI.hospital_guid, PatientBMI.encounter_guid, PatientBMI.patient_guid)
Index('idx_patient_hospital_encounter', PatientHospitalEncounter.hospital_guid, PatientHospitalEncounter.encounter_guid, PatientHospitalEncounter.patient_guid)
Index('idx_patient_insurance', PatientInsurance.hospital_guid, PatientInsurance.encounter_guid, PatientInsurance.patient_guid, PatientInsurance.sequence_number, PatientInsurance.group_name)
Index('idx_patient_procedure', PatientProcedure.hospital_guid, PatientProcedure.encounter_guid, PatientProcedure.patient_guid, PatientProcedure.procedure_name, PatientProcedure.sequence_number)
Index('idx_patient_profile', PatientProfile.hospital_guid, PatientProfile.encounter_guid, PatientProfile.patient_guid)
Index('idx_patient_cpt', PatientCPT.hospital_guid, PatientCPT.encounter_guid, PatientCPT.patient_guid, PatientCPT.seq, PatientCPT.cpt)
Index('idx_patient_diagnosis', PatientDiagnosis.hospital_guid, PatientDiagnosis.encounter_guid, PatientDiagnosis.patient_guid, PatientDiagnosis.sequence_number)
Index('idx_patient_hcpcs', PatientHcpcs.hospital_guid, PatientHcpcs.encounter_guid, PatientHcpcs.patient_guid, PatientHcpcs.hcpcs_code)
Index('idx_patient_location', PatientLocation.hospital_guid, PatientLocation.encounter_guid, PatientLocation.patient_guid, PatientLocation.location_name, PatientLocation.location_group, PatientLocation.sequence_number)
Index('idx_patient_provider_interaction', PatientProviderInteraction.hospital_guid, PatientProviderInteraction.encounter_guid, PatientProviderInteraction.patient_guid, PatientProviderInteraction.provider_role)
Index('idx_patient_test_result', PatientTestResult.hospital_guid, PatientTestResult.encounter_guid, PatientTestResult.patient_guid, PatientTestResult.test_name, PatientTestResult.collection_time, PatientTestResult.received_time, PatientTestResult.result_time)
Index('idx_patient_vital_signs', PatientVitalSigns.hospital_guid, PatientVitalSigns.encounter_guid, PatientVitalSigns.patient_guid, PatientVitalSigns.mnemonic, PatientVitalSigns.date_given)
Index('idx_patient_drug', PatientDrug.hospital_guid, PatientDrug.encounter_guid, PatientDrug.patient_guid, PatientDrug.mnemonic, PatientDrug.date_given, PatientDrug.provider_name, PatientDrug.meds, PatientDrug.start_date)
Index('idx_patient_note', PatientNote.hospital_guid, PatientNote.encounter_guid, PatientNote.patient_guid, PatientNote.document_id)
Index('idx_temp_patient_note', TempPatientNote.hospital_guid, TempPatientNote.encounter_guid, TempPatientNote.patient_guid, TempPatientNote.document_id)
Index('idx_hospital_facility_name_id', HospitalFacilityNameId.hospital_guid, HospitalFacilityNameId.facility_name_id)