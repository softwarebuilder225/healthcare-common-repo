from pgvector.sqlalchemy import Vector
from sqlalchemy import ARRAY, BigInteger, Boolean, Column, Float, ForeignKey, Integer, String, Text, Date, DateTime, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from sqlalchemy.sql import text

from common.sqlalchemy_models.base_class import Base

# -------------------------------
# Base My Volunteer Tables
# -------------------------------

class MyVolunteers(Base):
    __tablename__ = 'my_volunteers'
    __table_args__ = (UniqueConstraint('org_id', 'source_id', name='uq_my_volunteers_org_id_source_id'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    ehr                         = Column(String)

    # Derived from fhir.fhir_patient
    race                        = Column(String)
    ethnicity                   = Column(String)    
    birthsex                    = Column(String)
    gender                      = Column(String)
    name                        = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)
    active                      = Column(Boolean)
    source_id                   = Column(String)    
    birth_date                  = Column(Date)

    # Derived from other sources
    age                         = Column(Integer)
    deceased                    = Column(Boolean)
    do_not_contact              = Column(Boolean)
    volunteer_list_names        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    volunteer_status            = Column(String)
 
    # My Volunteers specific fields
    display_demographic_details = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)
    display_smart_match_status  = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)
    display_enrollment_status   = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)
    key_trial                   = Column(String)
    last_seen_datetime          = Column(DateTime)
    closest_facility            = Column(Float)
    all_assigned_trials         = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    
    observations                = Column(ARRAY(JSONB), server_default=text("'{}'::jsonb[]"), nullable=False)
    notes                       = Column(String)
    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    additional_info             = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)

    # Relationships
    addresses = relationship("MyVolunteersAddress", back_populates="volunteer")
    care_plans = relationship("MyVolunteersCarePlan", back_populates="volunteer")
    conditions = relationship("MyVolunteersConditions", back_populates="volunteer")
    diagnostic_reports = relationship("MyVolunteersDiagnosticReport", back_populates="volunteer")
    document_references = relationship("MyVolunteersDocumentReference", back_populates="volunteer")
    medications = relationship("MyVolunteersMedications", back_populates="volunteer")
    vital_signs = relationship("MyVolunteersVitalSigns", back_populates="volunteer")
    lab_results = relationship("MyVolunteersLabResults", back_populates="volunteer")
    patient_notes = relationship("MyVolunteersNotes", back_populates="volunteer")
    procedures = relationship("MyVolunteersProcedures", back_populates="volunteer")
    medical_history = relationship("MyVolunteersMedicalHistory", back_populates="volunteer")
    allergy_intolerances = relationship("MyVolunteersAllergyIntolerance", back_populates="volunteer")
    data_stores = relationship("MyVolunteersDataStore", back_populates="volunteer")
    activities = relationship("MyVolunteersActivity", back_populates="volunteer") 
    enrollment_statuses = relationship("EnrollmentStatus", back_populates="volunteer")
    # queries = relationship("MyVolunteersQueries", back_populates="volunteer")
    documents = relationship("MyVolunteersDocuments", back_populates="volunteer")



class MyVolunteersAddress(Base):
    __tablename__ = 'my_volunteers_address'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'address_type', name='uq_my_volunteers_address'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    address_type                = Column(String, nullable=False)

    # Address fields
    line                        = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    city                        = Column(String)
    district                    = Column(String)
    state                       = Column(String)
    postal_code                 = Column(String)
    iso_country_code            = Column(String)

    location_id                 = Column(String)
    latitude                    = Column(Float)
    longitude                   = Column(Float)

    # Relationships
    volunteer                   = relationship("MyVolunteers", back_populates="addresses")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

# -------------------------------
# My Volunteer Portal Tables
# -------------------------------

# Table to store My Volunteer Uploaded Data - Reports
class MyVolunteersDataStore(Base):
    __tablename__ = 'my_volunteers_data_store'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'data_id', name='uq_my_volunteers_data_store'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    data_id                     = Column(String, nullable=False)

    data_date                   = Column(DateTime, server_default=func.now(), onupdate=func.now())
    upload_date                 = Column(DateTime, server_default=func.now(), onupdate=func.now())
    data_type                   = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    data_location               = Column(String)
    data_description            = Column(String)
    ocr_done                    = Column(Boolean)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)

    additional_info             = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)

    # Relationships
    volunteer                   = relationship("MyVolunteers", back_populates="data_stores")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



# Table for Volunteer Workflow Activities
class MyVolunteersActivity(Base):
    __tablename__ = 'my_volunteers_activity'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'activity_id', 'activity_type', name='uq_my_volunteers_activity'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    nct_id                      = Column(String, nullable=False)
    activity_id                 = Column(BigInteger, nullable=False)
    activity_type               = Column(String, nullable=False)
    activity_detail             = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))

    # Relationships
    volunteer                   = relationship("MyVolunteers", back_populates="activities")

    # Metadata

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class EnrollmentStatus(Base):
    __tablename__ = 'my_volunteers_enrollment_status'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'nct_id', 'stage_id', 'stage_status_id', name='uq_my_volunteers_enrollment_status'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    nct_id                      = Column(String, nullable=False)
    stage_id                    = Column(String, nullable=False)
    stage_status_id             = Column(String, nullable=False)
    
    # Enrollment fields
    version_id                  = Column(Integer)
    job_id                      = Column(Integer)
    stage_order                 = Column(Integer)
    stage_title                 = Column(String)
    stage_status_order          = Column(Integer)
    stage_status_title          = Column(String)
    stage_status_type           = Column(String)
    init_stage_status           = Column(Boolean)
    exit_stage_status           = Column(Boolean)
    current_stage               = Column(Boolean)
    
    # Relationships
    volunteer                   = relationship("MyVolunteers", back_populates="enrollment_statuses")


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

# -------------------------------
# Data Mapped from FHIR Tablles
# -------------------------------

class MyVolunteersCarePlan(Base):
    __tablename__ = 'my_volunteers_care_plan'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_care_plan'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)

    # Care plan fields - derived from KitsaFhirCarePlan
    care_plan_text          = Column(Text)
    created_date            = Column(DateTime)
    care_plan_category      = Column(String)
    care_plan_status        = Column(String)
    care_plan_intent        = Column(String)

    # Metadata
    care_plan_other_info    = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="care_plans")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    


class MyVolunteersConditions(Base):
    __tablename__ = 'my_volunteers_condition'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_condition'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)


    # Condition fields - derived from KitsaFhirCondition
    condition_code                = Column(String) 
    condition_name                = Column(String)
    condition_start_date          = Column(DateTime)
    condition_end_date            = Column(DateTime)
    
    condition_category            = Column(String)
    condition_status              = Column(String)  # active, resolved, recurring
    condition_severity            = Column(String)
    
    condition_other_info          = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # Relationships
    volunteer                       = relationship("MyVolunteers", back_populates="conditions")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class MyVolunteersDiagnosticReport(Base):
    __tablename__ = 'my_volunteers_diagnostic_report'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_diagnostic_report'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)


    # Diagnostic report fields - derived from KitsaFhirDiagnosticReport
    report_name             = Column(String)
    report_start_date       = Column(DateTime)
    report_end_date         = Column(DateTime)
    report_category         = Column(String)
    report_status           = Column(String)

    report_type             = Column(String)
    report_url              = Column(String)
    report_title            = Column(String)
    report_size             = Column(String)
    report_identifier       = Column(String)
    report_custodian        = Column(String)
    report_author           = Column(String)
    
    report_other_info       = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    
    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="diagnostic_reports")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class MyVolunteersDocumentReference(Base):
    __tablename__ = 'my_volunteers_document_reference'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_document_reference'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)


    # Document reference fields - derived from KitsaFhirDocumentReference
    doc_content             = Column(Text)
    doc_start_date          = Column(DateTime)
    doc_end_date            = Column(DateTime)

    doc_category            = Column(String)
    doc_status              = Column(String)

    doc_type                = Column(String)
    doc_url                 = Column(String)
    doc_title               = Column(String)
    doc_size                = Column(String)
    doc_identifier          = Column(String)
    doc_custodian           = Column(String)
    doc_author              = Column(String)
        
    doc_other_info          = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="document_references")
    

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class MyVolunteersMedications(Base):
    __tablename__ = 'my_volunteers_medication'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_medications'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)


    # Medication fields - derived from KitsaFhirMedicationRequest
    med_code                = Column(String)  
    med_name                = Column(String)
    med_other_name          = Column(String)
    med_start_date          = Column(DateTime)
    med_end_date            = Column(DateTime)

    med_dosage              = Column(String) 
    med_frequency           = Column(String)
    med_route               = Column(String)
    med_reason              = Column(String)

    med_category            = Column(String)
    med_status              = Column(String)
    med_intent              = Column(String)  # Added from FHIR model
    
    # Added from FHIR models
    med_reference           = Column(String)
    
    med_other_info          = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="medications")
    


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyVolunteersVitalSigns(Base):
    __tablename__ = 'my_volunteers_observation_vs'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_vital_signs'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)


    # Vital sign fields - derived from KitsaFhirObservationVitalSign
    vs_code                 = Column(String)  
    vs_name                 = Column(String)
    vs_start_date           = Column(DateTime)
    vs_end_date             = Column(DateTime)
    
    vs_result_value         = Column(String)
    vs_result_unit          = Column(String)
    vs_ref_range            = Column(String)
    vs_ref_range_low        = Column(String)
    vs_ref_range_high       = Column(String)

    vs_position             = Column(String)  # sitting, standing, etc.
    vs_method               = Column(String)

    vs_category             = Column(String)
    vs_status               = Column(String)
    vs_severity             = Column(String)
    
    
    vs_other_info           = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    
    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="vital_signs")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}




class MyVolunteersLabResults(Base):
    __tablename__ = 'my_volunteers_observation_lb'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_lab_results'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)


    # Lab result fields - derived from KitsaFhirObservationLabResult
    lb_code                 = Column(String)  
    lb_name                 = Column(String)
    lb_start_date           = Column(DateTime)
    lb_end_date             = Column(DateTime)
    
    lb_result_value         = Column(String)
    lb_result_unit          = Column(String)
    lb_ref_range            = Column(String)
    lb_ref_range_low        = Column(String)
    lb_ref_range_high       = Column(String)

    lb_category             = Column(String)  # Added from FHIR model    
    lb_status               = Column(String)  # normal, abnormal, critical
    lb_severity             = Column(String)
    
    lb_other_info           = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    
    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="lab_results")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class MyVolunteersNotes(Base):
    __tablename__ = 'my_volunteers_patient_notes'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'internal_id', name='uq_my_volunteers_notes'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    internal_id             = Column(Integer, nullable=False)  
    source_id               = Column(String)

    
    # Notes fields - from KitsaFhirPatientNotes
    clinical_notes_text         = Column(Text)
    clinical_notes_date         = Column(String)
    clinical_notes_category     = Column(String)
    clinical_notes_text_hash    = Column(String)

    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="patient_notes")
    

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class MyVolunteersProcedures(Base):
    __tablename__ = 'my_volunteers_procedure'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_procedure'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)

    # Procedure fields - derived from KitsaFhirPatientProcedure
    proc_code               = Column(String)  
    proc_name               = Column(String)  # Maps to code_text
    proc_start_date         = Column(DateTime)  # Maps to performed_date_time
    proc_end_date           = Column(DateTime)
    
    proc_result_value       = Column(String)
    proc_result_unit        = Column(String)

    proc_category           = Column(String)
    proc_status             = Column(String)  # completed, scheduled, cancelled
    proc_severity           = Column(String)

    proc_other_info         = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="procedures")
    

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyVolunteersMedicalHistory(Base):
    __tablename__ = 'my_volunteers_medical_history'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_medical_history'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)

    mh_code                 = Column(String)  
    mh_name                 = Column(String)
    mh_start_date           = Column(DateTime)
    mh_end_date             = Column(DateTime)
    
    mh_category             = Column(String)
    mh_status               = Column(String)  # active, resolved, ongoing
    mh_severity             = Column(String)
        
    mh_other_info           = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="medical_history")
    

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class MyVolunteersAllergyIntolerance(Base):
    __tablename__ = 'my_volunteers_allergy_intolerance'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'source_id', name='uq_my_volunteers_allergy_intolerance'), {'schema': 'patschema'})


    id = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)

    # IDs from FHIR Model
    ehr                     = Column(String, nullable=False)
    source_id               = Column(String, nullable=False)

    alrgint_code                 = Column(String)  
    alrgint_name                 = Column(String)
    alrgint_start_date           = Column(DateTime)
    alrgint_end_date             = Column(DateTime)

    alrgint_reaction             = Column(String)

    alrgint_category             = Column(String)
    alrgint_status               = Column(String)
    alrgint_severity             = Column(String)
        
    alrgint_other_info           = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    
    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="allergy_intolerances")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class MyVolunteersQueries(Base):
    __tablename__ = 'my_volunteers_queries'
    __table_args__ = (UniqueConstraint('org_id', 'query_title', name='uq_my_volunteers_queries'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    query_title                 = Column(String, nullable=False)
    query                       = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    query_display               = Column(String)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    additional_info             = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))

    # Relationships
    # volunteer               = relationship("MyVolunteers", back_populates="queries")

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyVolunteersDocuments(Base):
    __tablename__ = 'my_volunteers_documents'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'source_id', name='uq_my_volunteers_documents'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    source_id               = Column(String, nullable=False)

    source                  = Column(String)
    fhir_reference          = Column(String)
    doc_title               = Column(String)
    doc_filetype            = Column(String)
    doc_hash                = Column(Text)
    doc_date                = Column(DateTime(timezone=True))
    doc_type                = Column(String)
    doc_category            = Column(String)
    doc_status              = Column(String)

    doc_filename            = Column(String)
    s3_key                  = Column(String)
    ocr_done                = Column(Boolean, server_default='false', nullable=False)

    notes                   = Column(String)
    tags                    = Column(ARRAY(String), server_default=text("'{}'::character varying[]"), nullable=False)
    additional_info         = Column(JSONB, server_default=text("'{}'::jsonb"), nullable=False)

    # Relationships
    volunteer               = relationship("MyVolunteers", back_populates="documents")


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}

class MyVolunteersEhrEmbeddings(Base):
    __tablename__ = 'my_volunteers_ehr_embeddings'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'embedding_model_name', 'ehr_section_name', 'ehr_section_hash', 'chunk_id', name='uq_my_volunteers_ehr_embeddings'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    
    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    ehr                         = Column(String(50), nullable=False)
    
    embedding_model_name        = Column(String(100), nullable=False)
    ehr_section_name            = Column(String(100), nullable=False)
    ehr_section_hash            = Column(String(64), nullable=False)
    chunk_id                    = Column(Integer, nullable=False)

    chunk_text                  = Column(Text)
    chunk_token_count           = Column(Integer)
    chunk_embeddings_1024       = Column(Vector(1024))


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    
class MyVolunteersNotesEmbeddings(Base):
    __tablename__ = 'my_volunteers_patient_notes_embeddings'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'ehr', 'internal_id', 'embedding_model_name', 'chunk_id', name='uq_my_volunteers_notes_embeddings'), {'schema': 'patschema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"), nullable=False)
    volunteer_id                = Column(Integer, ForeignKey('patschema.my_volunteers.id', ondelete="CASCADE"), nullable=False)
    ehr                         = Column(String(50), nullable=False)

    internal_id                 = Column(Integer, nullable=False)
    embedding_model_name        = Column(String(100), nullable=False)
    chunk_id                    = Column(Integer, nullable=False)

    clinical_notes_token_count  = Column(Integer)
    clinical_notes_text_hash    = Column(String(64))
    chunk_text                  = Column(Text)
    chunk_start                 = Column(Integer)
    chunk_token_count           = Column(Integer)
    chunk_embeddings_1024       = Column(Vector(1024))
    embedding_model_length      = Column(Integer)


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}