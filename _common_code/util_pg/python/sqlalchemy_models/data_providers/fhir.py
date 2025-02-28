from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Boolean, Column, Integer, String, Text, Date, DateTime, UniqueConstraint, func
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
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    id              = Column(String, primary_key=True)

    # Other columns
    identifier      = Column(JSONB)
    extension       = Column(JSONB)
    address         = Column(JSONB)
    gender          = Column(String)
    name            = Column(JSONB)
    active          = Column(Boolean)
    telecom         = Column(JSONB)
    communication   = Column(JSONB)
    birth_date      = Column(Date)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirCarePlan(Base):
    __tablename__ = 'kitsa_fhir_care_plan'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_care_plan'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    internal_id     = Column(Integer, primary_key=True)
    
    # Other columns
    id                      = Column(String)            # Do we need to set it as primary key instead of the internal_id?
    subject_reference       = Column(String)
    subject_display         = Column(String)
    text_div                = Column(Text)
    text_status             = Column(String)
    category_coding_code    = Column(JSONB)
    intent                  = Column(String)
    status                  = Column(String)
    created                 = Column(DateTime(timezone=True))

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirCondition(Base):
    __tablename__ = 'kitsa_fhir_condition'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'id', name='uq_kitsa_fhir_condition'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    # internal_id     = Column(Integer, primary_key=True)
    id              = Column(String, primary_key=True)        # Do we need to set it as primary key instead of the internal_id?
    
    # Other columns
    code_coding_code            = Column(String)
    code_coding_display         = Column(String)
    subject_reference           = Column(String)
    recorded_date               = Column(DateTime(timezone=True))
    encounter_reference         = Column(String)
    category_coding_code        = Column(JSONB)
    clinical_status_coding_code = Column(JSONB)
    onset_date_time             = Column(DateTime(timezone=True))

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirDiagnosticReport(Base):
    __tablename__ = 'kitsa_fhir_diagnostic_report'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'id', name='uq_kitsa_fhir_diagnostic_report'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    # internal_id     = Column(Integer, primary_key=True)
    id              = Column(String, primary_key=True)        # Do we need to set it as primary key instead of the internal_id?
    
    # Other columns
    code_text               = Column(String)
    effective_date_time     = Column(DateTime(timezone=True))
    subject_reference       = Column(String)                      # This can be used to detect the volunteer_id and no need to store.
    encounter_reference     = Column(String)
    category_coding_code    = Column(JSONB)
    issued                  = Column(DateTime(timezone=True))
    status                  = Column(String)
    result_reference    = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirDocumentReference(Base):
    __tablename__ = 'kitsa_fhir_document_reference'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'id', name='uq_kitsa_fhir_diagnostic_report'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    # internal_id     = Column(Integer, primary_key=True)
    id              = Column(String, primary_key=True)        # Do we need to set it as primary key instead of the internal_id?
    
    # Other columns
    date                        = Column(DateTime(timezone=True))
    custodian_reference         = Column(String)
    author_reference            = Column(String)
    type_coding_code            = Column(JSONB)
    content                     = Column(JSONB)
    # Do we have to store all the content below in content field?
    # [
    #     {
    #     "attachment": {
    #         "data": "U1NBbUlFUWdRV0p6WTJWemN3PT0=",
    #         "contentType": "text/plain"
    #     },
    #     "format": {
    #         "code": "urn:ihe:iti:xds:2017:mimeTypeSufficient",
    #         "system": "http://ihe.net/fhir/ValueSet/IHE.FormatCode.codesystem",
    #         "display": "mimeType Sufficient"
    #     }
    #     }
    # ]
    context_period_start            = Column(DateTime(timezone=True))
    context_period_end              = Column(DateTime(timezone=True))
    context_encounter_reference     = Column(JSONB)
    category_coding_code            = Column(JSONB)
    status                          = Column(String)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirMedication(Base):
    __tablename__ = 'kitsa_fhir_medication'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'id', name='uq_kitsa_fhir_medication'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    id              = Column(String, primary_key=True)

    # Other columns
    code_coding_code        = Column(String)
    code_coding_display     = Column(String)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirMedicationRequest(Base):
    __tablename__ = 'kitsa_fhir_medication_request'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'id', name='uq_kitsa_fhir_medication_request'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id                              = Column(String, primary_key=True)
    ehr                                 = Column(String, primary_key=True)
    volunteer_id                        = Column(String, primary_key=True)
    medication_reference_reference      = Column(String, primary_key=True)
    id                                  = Column(String, primary_key=True)

    # Other columns
    requester_reference         = Column(String)
    reported_boolean            = Column(Boolean)
    authored_on                 = Column(DateTime(timezone=True))
    dosage_instruction          = Column(JSONB)
    encounter_reference         = Column(String)
    intent                      = Column(String)
    status                      = Column(String)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())


class KitsaFhirObservation(Base):
    __tablename__ = 'kitsa_fhir_observation'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'id', name='uq_kitsa_fhir_observation'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id          = Column(String, primary_key=True)
    ehr             = Column(String, primary_key=True)
    volunteer_id    = Column(String, primary_key=True)
    id              = Column(String, primary_key=True)

    # Other columns
    code_coding_code        = Column(String)
    code_coding_display     = Column(String)
    effective_date_time     = Column(Date)
    category_coding_code    = Column(JSONB)
    status                  = Column(String)
    value_quantity_unit     = Column(String)
    value_quantity_code     = Column(String)
    value_quantity_value    = Column(String)
    component               = Column(JSONB)

    last_updated_timestamp  = Column(DateTime, server_default=func.now(), onupdate=func.now())
