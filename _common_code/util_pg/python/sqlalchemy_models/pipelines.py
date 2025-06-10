from typing import Any, Dict
from datetime import date, datetime, timezone

from sqlalchemy                     import inspect, Column, String, Integer, UniqueConstraint, ARRAY, DateTime, BigInteger
from sqlalchemy.dialects.postgresql import JSONB

from .base_class import Base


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
    data_download_docs_status       = Column(JSONB, nullable=False, server_default='{}')
    data_docs_ocr_status            = Column(JSONB, nullable=False, server_default='{}')
    data_load_to_patschema_status   = Column(JSONB, nullable=False, server_default='{}')
    data_post_process_status        = Column(JSONB, nullable=False, server_default='{}')
    job_owner                       = Column(JSONB, nullable=False, server_default='{}')

    tags                            = Column(ARRAY(String), nullable=False, server_default='{}')
    notes                           = Column(String)
    resource_config                 = Column(JSONB, nullable=False, server_default='{}')
    additional_info                 = Column(JSONB, nullable=False, server_default='{}')

    created_at      = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    created_by      = Column(BigInteger , nullable=True)
    updated_at      = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_by      = Column(BigInteger , nullable=True)


class KitsaOperationsPipelineStatus(Base):
    __tablename__ = 'kitsa_operations_pipeline_status'
    __table_args__ = (UniqueConstraint('pipeline_name', 'pipeline_stage', name='uq_kitsa_operations_pipeline_status'), {'schema': 'kitsa'})

    id              = Column(BigInteger , primary_key=True, autoincrement=True)
    pipeline_name   = Column(String     , nullable=False)
    pipeline_stage  = Column(String     , nullable=False)

    current_status  = Column(String)
    start_date      = Column(DateTime(timezone=True))
    completion_date = Column(DateTime(timezone=True))

    details         = Column(JSONB, nullable=False, server_default='{}')
    job_owner       = Column(JSONB, nullable=False, server_default='{}')

    tags            = Column(ARRAY(String), nullable=False, server_default='{}')
    notes           = Column(String)
    resource_config = Column(JSONB, nullable=False, server_default='{}')
    additional_info = Column(JSONB, nullable=False, server_default='{}')

    created_at      = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    created_by      = Column(BigInteger , nullable=True)
    updated_at      = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_by      = Column(BigInteger , nullable=True)

    def to_dict(self) -> Dict[str, Any]:
        return {
            c.key: getattr(self, c.key).strftime('%Y-%m-%d %H:%M:%S')
                if isinstance(getattr(self, c.key), (datetime, date))
                else getattr(self, c.key)
            for c in inspect(self).mapper.column_attrs}
