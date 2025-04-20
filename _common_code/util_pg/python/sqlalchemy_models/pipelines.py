from sqlalchemy             import Column, String, Index, Boolean, Integer, Numeric, UniqueConstraint, ARRAY, JSON, Float, DateTime, func, BigInteger
from sqlalchemy.dialects.postgresql import JSONB

from .base import Base


class KitsaPipelineEHRETLStatus(Base):
    __tablename__ = 'kitsa_pipeline_ehr_etl_status'
    __table_args__ = (UniqueConstraint('org_id', 'ehr', 'job_id', name='uq_kitsa_pipeline_ehr_etl_status'), {'schema': 'kitsa'})

    id                              = Column(BigInteger , primary_key=True, autoincrement=True)
    org_id                          = Column(String     , nullable=False)
    ehr                             = Column(String     , nullable=False)
    job_id                          = Column(Integer    , nullable=False)

    current_status                  = Column(String)
    start_date                      = Column(DateTime(timezone=True))
    completion_date                 = Column(DateTime(timezone=True))

    data_download_status            = Column(JSONB, nullable=False, server_default='{}')
    data_load_to_fhir_status        = Column(JSONB, nullable=False, server_default='{}')
    data_load_to_patschema_status   = Column(JSONB, nullable=False, server_default='{}')
    data_post_process_status        = Column(JSONB, nullable=False, server_default='{}')
    job_owner                       = Column(JSONB, nullable=False, server_default='{}')

    tags                            = Column(ARRAY(String), nullable=False, server_default='{}')
    notes                           = Column(String)
    additional_info                 = Column(JSONB, nullable=False, server_default='{}')

    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
 