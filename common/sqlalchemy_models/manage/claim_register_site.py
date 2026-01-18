from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum, func
from sqlalchemy.sql import text
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import ARRAY
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base

# Avoid circular import by using string-based relationships
# from common.sqlalchemy_models.sites.site import KitsaSite


class RequestSiteStatus(enum.Enum):
    NEW_REQUEST = "new_request"
    IN_REVIEW   = "in_review"
    APPROVED    = "approved"
    REJECTED    = "rejected"


class ClaimSiteRequest(Base):
    __tablename__ = 'claim_site_request'
    __table_args__ = (
        UniqueConstraint('site_id', 'contact_email', name='uq_claim_site_request'),
        {'schema': 'sites'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='CASCADE'), nullable=False)
    name                = Column(String(255), nullable=False)
    contact_email       = Column(String(255), nullable=False)
    contact_phone       = Column(String(255))
    role                = Column(String(255))
    comment             = Column(String(500), nullable=True)

    status              = Column(Enum(RequestSiteStatus, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False, default=RequestSiteStatus.NEW_REQUEST)
    tags                = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    notes               = Column(Text)


    # Relationship - Add passive_deletes=True
    site = relationship("KitsaSite", back_populates="claim_site", passive_deletes=True)




class RegisterSiteRequest(Base):
    __tablename__ = 'register_site_request'
    __table_args__ = (
        UniqueConstraint('site_name', 'contact_email', name='uq_register_site_request'),
        {'schema': 'sites'}
    )

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id             = Column(BigInteger, ForeignKey('sites.sites.id', ondelete='SET NULL'), nullable=True)
    site_name           = Column(String(255), nullable=False)
    site_address        = Column(String(255), nullable=False)
    site_address2       = Column(String(255))
    site_city           = Column(String(255), nullable=False)
    site_state          = Column(String(255), nullable=False)
    site_zip_code       = Column(String(255), nullable=False)
    site_country        = Column(String(255), nullable=False)
    site_latitude       = Column(Numeric(10, 6))
    site_longitude      = Column(Numeric(10, 6))

    contact_name        = Column(String(255), nullable=False)
    contact_email       = Column(String(255), nullable=False)
    contact_phone       = Column(String(255))
    role                = Column(String(255))
    comment             = Column(String(500), nullable=True)

    status              = Column(Enum(RequestSiteStatus, values_callable=lambda x: [e.value for e in x], schema='sites'), nullable=False, default=RequestSiteStatus.NEW_REQUEST)
    tags                = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    notes               = Column(String(255))

    approved_by         = Column(BigInteger, ForeignKey('users.users.id', ondelete='SET NULL'), nullable=True)
    approved_at         = Column(DateTime(timezone=True), nullable=True)
    rejection_reason    = Column(Text, nullable=True)

    site = relationship("KitsaSite", back_populates="register_site", passive_deletes=True)
