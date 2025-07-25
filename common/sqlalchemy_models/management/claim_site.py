from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, func
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base

class ClaimSiteStatus(enum.Enum):
    NEW_REQUEST = "new_request"
    IN_REVIEW   = "in_review"
    VERIFIED    = "verified"
    REJECTED    = "rejected"

class ClaimSite(Base):
    __tablename__ = 'claim_sites'
    __table_args__ = (
        UniqueConstraint('site_id', 'name', name='uq_claim_sites', 
                        deferrable=True, initially='DEFERRED'),
        {'schema': 'sites'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    name                = Column(String(255), nullable=False)
    contact_email       = Column(String(255), nullable=False)
    contact_phone       = Column(String(255))
    role                = Column(String(255))
    comment             = Column(String(500), nullable=True)

    status              = Column(Enum(ClaimSiteStatus, schema='sites'), nullable=False, default=ClaimSiteStatus.NEW_REQUEST)
    tags                = Column(ARRAY(String), server_default='{}')
    notes               = Column(Text)

    created_at          = Column(DateTime(timezone=True), server_default=func.now())
    updated_at          = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationship - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="claim_sites", passive_deletes=True)

