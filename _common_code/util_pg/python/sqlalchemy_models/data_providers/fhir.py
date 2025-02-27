from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, String, Text, DateTime, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB


class Base(DeclarativeBase):
    pass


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
    created                 = Column(DateTime(timezone=True))
    subject_reference       = Column(String)
    subject_display         = Column(String)
    id                      = Column(String)
    text_div                = Column(Text)
    text_status             = Column(String)
    category_coding_code    = Column(JSONB)
    intent                  = Column(String)
    status                  = Column(String)
