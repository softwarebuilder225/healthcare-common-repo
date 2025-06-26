from typing                 import Any, Dict
from datetime               import datetime, date

from sqlalchemy             import ARRAY, BigInteger, Column, String, DateTime, Integer, UniqueConstraint, inspect
from sqlalchemy.dialects.postgresql import JSONB

from common.sqlalchemy_models.base_class import Base


class KitsaOperationsPipelineStatus(Base):
    __tablename__ = 'kitsa_operations_pipeline_status'
    __table_args__ = (UniqueConstraint('pipeline_name', 'pipeline_stage', name='uq_kitsa_operations_pipeline_status'), {'schema': 'kitsa'})

    id              = Column(BigInteger , primary_key=True, autoincrement=True)
    pipeline_name   = Column(String     , nullable=False)
    pipeline_stage  = Column(String     , nullable=False)

    display_order   = Column(Integer    , nullable=False, server_default='1')
    current_status  = Column(String)
    start_date      = Column(DateTime(timezone=True))
    completion_date = Column(DateTime(timezone=True))

    details         = Column(JSONB, nullable=False, server_default='{}')
    job_owner       = Column(JSONB, nullable=False, server_default='{}')

    tags            = Column(ARRAY(String), nullable=False, server_default='{}')
    notes           = Column(String)
    resource_config = Column(JSONB, nullable=False, server_default='{}')
    additional_info = Column(JSONB, nullable=False, server_default='{}')

    def to_dict(self) -> Dict[str, Any]:
        return {
            c.key: getattr(self, c.key).strftime('%Y-%m-%d %H:%M:%S')
                if isinstance(getattr(self, c.key), (datetime, date))
                else getattr(self, c.key)
            for c in inspect(self).mapper.column_attrs}
