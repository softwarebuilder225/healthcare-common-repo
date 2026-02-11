from sqlalchemy                     import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.sql                 import text

from common.sqlalchemy_models.base_class    import Base
from .enum                                  import DeliverableType




class RefDeliverables(Base):
    __tablename__ = "ref_deliverables"
    __table_args__ = (
        UniqueConstraint('deliverable_uq_id', name='uq_ref_deliverables_deliverable_uq_id'),
        {'schema': 'my_trials'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_uq_id   = Column(Enum(DeliverableType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, unique=True)
    name                = Column(String(255), nullable=False)
    description         = Column(Text)
    stage               = Column(String(100))
    category            = Column(String(100))
    display_order       = Column(Integer, nullable=True)
    notes               = Column(Text)
    tags                = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))