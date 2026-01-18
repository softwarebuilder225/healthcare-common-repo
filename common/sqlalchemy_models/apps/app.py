from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.sql import func, text
from datetime import datetime, timezone

from common.sqlalchemy_models.base_class import Base

# -------------------------------------------------------------------------
# Imports for FKs and relationships
# -------------------------------------------------------------------------
from common.sqlalchemy_models.user.org import Organization


class AppList(Base):
    __tablename__ = "app_list"
    __table_args__ = (
        UniqueConstraint('app_uq_name_id', name='uq_apps_app_uq_name_id'),
        {'schema': 'kitsa'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    app_uq_name_id      = Column(String(100), nullable=False)
    name                = Column(String(255), nullable=False)
    description         = Column(Text)
    category            = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    type                = Column(ARRAY(String), nullable=False, server_default=text("'{}'::character varying[]"))
    vendor              = Column(String(255))
    vendor_website      = Column(String(512))
    documentation_url   = Column(String(512))
    support_email       = Column(String(255))
    support_phone       = Column(String(50))
    version             = Column(String(50))
    is_featured         = Column(Boolean, default=False)
    is_active           = Column(Boolean, default=True)
    is_verified         = Column(Boolean, default=False)
    pricing_model       = Column(JSONB, server_default=text("'{}'::jsonb"))
    app_info            = Column(JSONB, server_default=text("'{}'::jsonb"))
    app_config          = Column(JSONB, server_default=text("'{}'::jsonb"))  # Technical requirements, APIs, etc.
    
    # Relationships
    org_app_access      = relationship("OrgAppAccess", back_populates="app", cascade="all, delete-orphan", passive_deletes=True)
    
    @classmethod
    def generate_app_id(cls, name: str) -> str:
        """Generate a unique app ID based on app name"""
        import uuid
        import re
        # Clean the name and create a base ID
        clean_name = re.sub(r'[^a-zA-Z0-9]', '_', name.lower())
        return f"{clean_name}_{uuid.uuid4().hex[:8]}"


class OrgAppAccess(Base):
    __tablename__ = "org_app_access"
    __table_args__ = (
        UniqueConstraint('app_id', 'org_id', name='uq_apps_org_app_access'),
        {'schema': 'kitsa'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    app_id              = Column(BigInteger, ForeignKey('kitsa.app_list.id', ondelete='CASCADE'), nullable=False)
    org_id              = Column(BigInteger, ForeignKey('users.organizations.id', ondelete='CASCADE'), nullable=False)
    is_active           = Column(Boolean, default=True)
    access_level        = Column(String(50), default='basic')
    subscription_start  = Column(DateTime(timezone=True))
    subscription_end    = Column(DateTime(timezone=True))
    tags                = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes               = Column(Text)
    additional_config   = Column(JSONB, server_default=text("'{}'::jsonb"))
    usage_metrics       = Column(JSONB, server_default=text("'{}'::jsonb"))  # Track usage patterns, API calls, etc.
    
    # Relationships
    app                 = relationship("AppList", back_populates="org_app_access", passive_deletes=True)
    organization        = relationship("Organization", back_populates="app_access", passive_deletes=True)