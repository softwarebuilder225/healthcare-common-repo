from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, String, Text, DateTime, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB


class Base(DeclarativeBase):
    pass


class KitsaFhirCarePlan(Base):
    __tablename__ = 'kitsa_fhir_care_plan'
    __table_args__ = (
        UniqueConstraint('org_id', 'ehr', 'volunteer_id', 'internal_id', name='uq_kitsa_fhir_care_plan'),
        Index('ix_fhir_kitsa_fhir_care_plan_org_id', 'org_id'),
        Index('ix_fhir_kitsa_fhir_care_plan_volunteer_id', 'volunteer_id'),
        Index('ix_fhir_kitsa_fhir_care_plan_org_volunteer', 'org_id', 'volunteer_id'),
        {'schema': 'fhir'}
    )

    # Primary key columns
    org_id = Column(String(255), primary_key=True)
    ehr = Column(String(50), primary_key=True)
    volunteer_id = Column(String(255), primary_key=True)
    internal_id = Column(Integer, primary_key=True)
    
    # Other columns
    created = Column(DateTime(timezone=True))
    subject_reference = Column(String(255))
    subject_display = Column(String(255))
    id = Column(String(100))
    text_div = Column(Text)
    text_status = Column(String(50))
    category_coding_code = Column(JSONB)
    intent = Column(String(50))
    status = Column(String(50))
