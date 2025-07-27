from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, func
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base

class ClaimRegisterSiteStatus(enum.Enum):
    NEW_REQUEST = "new_request"
    IN_REVIEW   = "in_review"
    VERIFIED    = "verified"
    REJECTED    = "rejected"

class ClaimRegisterSiteRequest(Base):
    __tablename__ = 'claim_register_site_request'
    __table_args__ = (
        {'schema': 'sites'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    type                = Column(String(20), nullable=False)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    name                = Column(String(255), nullable=False)
    contact_email       = Column(String(255), nullable=False)
    contact_phone       = Column(String(255))
    role                = Column(String(255))
    comment             = Column(String(500), nullable=True)

    status              = Column(Enum(ClaimRegisterSiteStatus, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False, default=ClaimRegisterSiteStatus.NEW_REQUEST)
    tags                = Column(ARRAY(String), server_default='{}')
    notes               = Column(Text)


    # Relationship - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="claim_register_site", passive_deletes=True)

