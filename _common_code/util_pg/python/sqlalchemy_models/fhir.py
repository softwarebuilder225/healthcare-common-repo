from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import BigInteger, Boolean, Column, Integer, String, Text, Date, DateTime, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB


class Base(DeclarativeBase):
    pass


class KitsaFhirPatient(Base):
    __tablename__ = 'kitsa_fhir_patient'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', name='uq_kitsa_fhir_patient'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)

    # Other columns
    mrn             = Column(String)
    internal_id     = Column(String)
    race            = Column(String)
    ethnicity       = Column(String)
    birthsex        = Column(String)
    gender_identity = Column(String)
    gender          = Column(String)
    name            = Column(JSONB)
    active          = Column(Boolean)
    telecom         = Column(JSONB)
    source_id       = Column(String)
    communication   = Column(JSONB)
    birth_date      = Column(Date)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirPatientAddress(Base):
    __tablename__ = 'kitsa_fhir_patient_address'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_patient_address'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    period_start    = Column(DateTime(timezone=True))
    city            = Column(String)
    line            = Column(JSONB)
    postal_code     = Column(String)
    state           = Column(String)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirCarePlan(Base):
    __tablename__ = 'kitsa_fhir_care_plan'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_care_plan'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    created                 = Column(DateTime(timezone=True))
    subject_reference       = Column(String)
    subject_display         = Column(String)
    source_id               = Column(String)
    text_div                = Column(Text)
    text_status             = Column(String)
    category_coding_code    = Column(JSONB)
    intent                  = Column(String)
    status                  = Column(String)
    other_info              = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirCondition(Base):
    __tablename__ = 'kitsa_fhir_condition'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_condition'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)
    
    # Other columns
    code_coding                 = Column(JSONB)
    verification_status_coding  = Column(JSONB)
    subject_reference           = Column(String)
    subject_display             = Column(String)
    recorded_date               = Column(DateTime(timezone=True))
    encounter_reference         = Column(String)
    source_id                   = Column(String)
    category                    = Column(JSONB)
    clinical_status_coding      = Column(JSONB)
    onset_date_time             = Column(DateTime(timezone=True))
    other_info                  = Column(JSONB)

    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirDiagnosticReport(Base):
    __tablename__ = 'kitsa_fhir_diagnostic_report'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_diagnostic_report'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    result                  = Column(JSONB)
    code_text               = Column(String)
    effective_date_time     = Column(DateTime(timezone=True))
    subject_reference       = Column(String)
    subject_display         = Column(String)
    source_id               = Column(String)
    encounter_reference     = Column(String)
    category                = Column(JSONB)
    issued                  = Column(DateTime(timezone=True))
    status                  = Column(String)
    other_info              = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirDocumentReference(Base):
    __tablename__ = 'kitsa_fhir_document_reference'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_document_reference'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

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
    source_id               = Column(String)
    category                = Column(JSONB)
    status                  = Column(String)
    other_info              = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirMedication(Base):
    __tablename__ = 'kitsa_fhir_medication'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_medication'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    code_coding     = Column(JSONB)
    source_id       = Column(String)
    other_info      = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirMedicationRequest(Base):
    __tablename__ = 'kitsa_fhir_medication_request'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_medication_request'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    requester_reference                 = Column(String)
    medication_reference_reference      = Column(String)
    reported_boolean                    = Column(Boolean)
    authored_on                         = Column(DateTime(timezone=True))
    dosage_instruction                  = Column(JSONB)
    subject_reference                   = Column(String)
    subject_display                     = Column(String)
    encounter_reference                 = Column(String)
    source_id                           = Column(String)
    intent                              = Column(String)
    status                              = Column(String)
    other_info                          = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirMedicationAdministration(Base):
    __tablename__ = 'kitsa_fhir_medication_administration'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_medication_administration'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    medication              = Column(String)
    dosage                  = Column(JSONB)
    recorded                = Column(DateTime(timezone=True))
    occurrence_date_time    = Column(DateTime(timezone=True))
    other_info              = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirObservationVitalSign(Base):
    __tablename__ = 'kitsa_fhir_observation_vs'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_observation_vs'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    component               = Column(JSONB)
    code_coding             = Column(JSONB)
    effective_date_time     = Column(Date)
    subject_reference       = Column(String)
    subject_display         = Column(String)
    source_id               = Column(String)
    category                = Column(JSONB)
    status                  = Column(String)
    value_quantity_unit     = Column(String)
    value_quantity_code     = Column(String)
    value_quantity_value    = Column(String)
    other_info              = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirObservationLabResult(Base):
    __tablename__ = 'kitsa_fhir_observation_lb'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_observation_lb'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    component               = Column(JSONB)
    code_coding             = Column(JSONB)
    effective_date_time     = Column(Date)
    subject_reference       = Column(String)
    subject_display         = Column(String)
    source_id               = Column(String)
    category                = Column(JSONB)
    status                  = Column(String)
    value_quantity_unit     = Column(String)
    value_quantity_code     = Column(String)
    value_quantity_value    = Column(String)
    reference_range         = Column(String)
    other_info              = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirPatientNotes(Base):
    __tablename__ = 'kitsa_fhir_patient_notes'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'clinical_notes_display_id', name='uq_fhir_kitsa_fhir_patient_notes'), {'schema': 'fhir'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    volunteer_id                = Column(String, primary_key=True)
    clinical_notes_id           = Column(String)
    clinical_notes_display_id   = Column(Integer, primary_key=True)
    clinical_notes_type         = Column(String)
    clinical_notes_date         = Column(String)
    clinical_notes_text         = Column(String)
    clinical_notes_text_hash    = Column(String)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirPatientProcedure(Base):
    __tablename__ = 'kitsa_fhir_patient_procedure'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_fhir_kitsa_fhir_patient_procedure'),
        {'schema': 'fhir'}
    )

    # Primary key columns (similar to your other FHIR models)
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Procedure-specific columns
    status                  = Column(String)  # "completed", "in-progress", etc.
    code_coding             = Column(JSONB)
    code_text               = Column(String)
    subject_reference       = Column(String)
    subject_display         = Column(String)
    source_id               = Column(String)
    performed_date_time     = Column(DateTime(timezone=True))
    other_info              = Column(JSONB)
    
    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirAllergyIntolerance(Base):
    __tablename__ = 'kitsa_fhir_allergy_intolerance'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_fhir_kitsa_fhir_allergy_intolerance'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)

    # Other columns
    clinical_status_coding      = Column(JSONB)
    verification_status_coding  = Column(JSONB)
    code_coding                 = Column(JSONB)
    code_text                   = Column(String)
    patient_reference           = Column(String)
    patient_display             = Column(String)
    reaction                    = Column(JSONB)
    source_id                   = Column(String)
    category                    = Column(JSONB)
    criticality                 = Column(String)
    recorded_date               = Column(DateTime(timezone=True))
    onset_date_time             = Column(DateTime(timezone=True))
    last_occurrence_date        = Column(DateTime(timezone=True))
    other_info                  = Column(JSONB)

    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())
