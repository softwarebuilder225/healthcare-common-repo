from sqlalchemy import BigInteger, Boolean, Column, ForeignKey, Integer, String, Text, Date, DateTime, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import text
from sqlalchemy.orm import relationship

from common.sqlalchemy_models.base_class import Base


class KitsaFhirPatient(Base):
    __tablename__ = 'fhir_patient'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr',  'source_id', name='uq_fhir_patient'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    ehr             = Column(String, nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    mrn             = Column(String)
    birth_date      = Column(Date)
    age             = Column(Integer)
    race            = Column(String)
    ethnicity       = Column(String)
    birthsex        = Column(String)
    gender_identity = Column(String)
    gender          = Column(String)
    name            = Column(JSONB)
    active          = Column(Boolean)
    telecom         = Column(JSONB)
    communication   = Column(JSONB)

    other_info              = Column(JSONB)

    # Relationships
    addresses = relationship("KitsaFhirPatientAddress", back_populates="patient")
    care_plans = relationship("KitsaFhirCarePlan", back_populates="patient")
    conditions = relationship("KitsaFhirCondition", back_populates="patient")
    diagnostic_reports = relationship("KitsaFhirDiagnosticReport", back_populates="patient")
    document_references = relationship("KitsaFhirDocumentReference", back_populates="patient")
    medications = relationship("KitsaFhirMedication", back_populates="patient")
    medication_requests = relationship("KitsaFhirMedicationRequest", back_populates="patient")
    medication_administrations = relationship("KitsaFhirMedicationAdministration", back_populates="patient")
    observations_vs = relationship("KitsaFhirObservationVitalSign", back_populates="patient")
    observations_lb = relationship("KitsaFhirObservationLabResult", back_populates="patient")
    patient_notes = relationship("KitsaFhirPatientNotes", back_populates="patient")
    patient_procedures = relationship("KitsaFhirPatientProcedure", back_populates="patient")
    allergy_intolerances = relationship("KitsaFhirAllergyIntolerance", back_populates="patient")


    



class KitsaFhirPatientAddress(Base):
    __tablename__ = 'fhir_patient_address'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_patient_address'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)
    # Other columns
    period_start     = Column(DateTime(timezone=True))
    city             = Column(String)
    line             = Column(JSONB)
    postal_code      = Column(String)
    state            = Column(String)
    iso_country_code = Column(String)

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="addresses")


class KitsaFhirCarePlan(Base):
    __tablename__ = 'fhir_care_plan'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_care_plan'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    created                 = Column(DateTime(timezone=True))
    subject_reference       = Column(String)
    subject_display         = Column(String)
    text_div                = Column(Text)
    text_status             = Column(String)
    category_coding_code    = Column(JSONB)
    intent                  = Column(String)
    status                  = Column(String)

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="care_plans")

class KitsaFhirCondition(Base):
    __tablename__ = 'fhir_condition'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_condition'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)
    
    # Other columns
    code_coding                 = Column(JSONB)
    verification_status_coding  = Column(JSONB)
    subject_reference           = Column(String)
    subject_display             = Column(String)
    recorded_date               = Column(DateTime(timezone=True))
    encounter_reference         = Column(String)
    category                    = Column(JSONB)
    clinical_status_coding      = Column(JSONB)
    onset_date_time             = Column(DateTime(timezone=True))

    other_info                  = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="conditions")


class KitsaFhirDiagnosticReport(Base):
    __tablename__ = 'fhir_diagnostic_report'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_diagnostic_report'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    result                  = Column(JSONB)
    code_text               = Column(String)
    effective_date_time     = Column(DateTime(timezone=True))
    subject_reference       = Column(String)
    subject_display         = Column(String)
    encounter_reference     = Column(String)
    category                = Column(JSONB)
    issued                  = Column(DateTime(timezone=True))
    status                  = Column(String)

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="diagnostic_reports")



class KitsaFhirDocumentReference(Base):
    __tablename__ = 'fhir_document_reference'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_document_reference'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    date                = Column(DateTime(timezone=True))
    identifier          = Column(JSONB)
    custodian_reference = Column(String)
    author              = Column(JSONB)
    subject_reference   = Column(String)
    subject_display     = Column(String)
    type_coding         = Column(JSONB)
    content             = Column(JSONB)

    context_period_start    = Column(DateTime(timezone=True))
    context_period_end      = Column(DateTime(timezone=True))
    context_encounter       = Column(JSONB)
    category                = Column(JSONB)
    status                  = Column(String)

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="document_references")


class KitsaFhirMedication(Base):
    __tablename__ = 'fhir_medication'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_medication'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    code_coding     = Column(JSONB)

    other_info      = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="medications")


class KitsaFhirMedicationRequest(Base):
    __tablename__ = 'fhir_medication_request'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_medication_request'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    requester_reference            = Column(String)
    medication_reference_reference = Column(String)
    reported_boolean               = Column(Boolean)
    authored_on                    = Column(DateTime(timezone=True))
    dosage_instruction             = Column(JSONB)
    subject_reference              = Column(String)
    subject_display                = Column(String)
    encounter_reference            = Column(String)
    intent                         = Column(String)
    status                         = Column(String)

    other_info              = Column(JSONB)
    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="medication_requests")


class KitsaFhirMedicationAdministration(Base):
    __tablename__ = 'fhir_medication_administration'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_medication_administration'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    medication              = Column(String)
    dosage                  = Column(JSONB)
    recorded                = Column(DateTime(timezone=True))
    occurrence_date_time    = Column(DateTime(timezone=True))

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="medication_administrations")


class KitsaFhirObservationVitalSign(Base):
    __tablename__ = 'fhir_observation_vs'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_observation_vs'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    component                     = Column(JSONB)
    code_coding                   = Column(JSONB)
    effective_date_time           = Column(Date)
    subject_reference             = Column(String)
    subject_display               = Column(String)
    category                      = Column(JSONB)
    status                        = Column(String)
    value_quantity_unit           = Column(String)
    value_quantity_code           = Column(String)
    value_quantity_value          = Column(String)

    code_text                     = Column(String)
    value_string                  = Column(String)
    value_codeable_concept_coding = Column(JSONB)

    other_info              = Column(JSONB)
    
    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="observations_vs")

class KitsaFhirObservationLabResult(Base):
    __tablename__ = 'fhir_observation_lb'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_observation_lb'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    component               = Column(JSONB)
    code_coding             = Column(JSONB)
    effective_date_time     = Column(Date)
    subject_reference       = Column(String)
    subject_display         = Column(String)
    category                = Column(JSONB)
    status                  = Column(String)
    value_quantity_unit     = Column(String)
    value_quantity_code     = Column(String)
    value_quantity_value    = Column(String)
    reference_range         = Column(String)

    code_text                       = Column(String)
    value_string                    = Column(String)
    value_codeable_concept_coding   = Column(JSONB)

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="observations_lb")



class KitsaFhirPatientNotes(Base):
    __tablename__ = 'fhir_patient_notes'
    __table_args__ = (UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'internal_id', name='uq_fhir_patient_notes'), {'schema': 'fhir'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=True)
    ehr                         = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=True)
    internal_id                 = Column(Integer, nullable=False)
    source_id                   = Column(String)

    clinical_notes_type         = Column(String)
    clinical_notes_date         = Column(String)
    clinical_notes_text         = Column(String)
    clinical_notes_text_hash    = Column(String)

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="patient_notes")

class KitsaFhirPatientProcedure(Base):
    __tablename__ = 'fhir_patient_procedure'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_patient_procedure'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Procedure-specific columns
    status                  = Column(String)  # "completed", "in-progress", etc.
    code_coding             = Column(JSONB)
    code_text               = Column(String)
    subject_reference       = Column(String)
    subject_display         = Column(String)
    performed_date_time     = Column(DateTime(timezone=True))
    based_on                = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)

    other_info              = Column(JSONB)

    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="patient_procedures")

class KitsaFhirAllergyIntolerance(Base):
    __tablename__ = 'fhir_allergy_intolerance'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'fhir_patient_id', 'source_id', name='uq_fhir_allergy_intolerance'),
        {'schema': 'fhir'}
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id          = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr             = Column(String, nullable=False)
    fhir_patient_id = Column(Integer, ForeignKey('fhir.fhir_patient.id', ondelete="CASCADE"), nullable=False)
    source_id       = Column(String, nullable=False)

    # Other columns
    clinical_status_coding      = Column(JSONB)
    verification_status_coding  = Column(JSONB)
    code_coding                 = Column(JSONB)
    code_text                   = Column(String)
    patient_reference           = Column(String)
    patient_display             = Column(String)
    reaction                    = Column(JSONB)
    category                    = Column(JSONB)
    criticality                 = Column(String)
    recorded_date               = Column(DateTime(timezone=True))
    onset_date_time             = Column(DateTime(timezone=True))
    last_occurrence_date        = Column(DateTime(timezone=True))

    other_info                  = Column(JSONB)
    # Relationship back to patient
    patient = relationship("KitsaFhirPatient", back_populates="allergy_intolerances")