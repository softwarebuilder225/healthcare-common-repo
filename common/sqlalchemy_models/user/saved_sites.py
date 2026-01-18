from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Table, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.sql import text
from datetime import datetime, timezone
import uuid

from common.sqlalchemy_models.base_class import Base

# -------------------------------------------------------------------------
# Import necessary models
# -------------------------------------------------------------------------
from common.sqlalchemy_models.user.user import User
# -------------------------------------------------------------------------

class UserSavedSite(Base):
    """Sites saved by users"""
    __tablename__ = "user_saved_sites"
    __table_args__ = (
        UniqueConstraint('user_id', 'site_id', name='uq_user_saved_sites'),
        {'schema': 'users'}
    )
    
    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id     = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)
    site_id     = Column(BigInteger, ForeignKey("sites.sites.id", ondelete="CASCADE"), nullable=False)

    tags        = Column(ARRAY(String), server_default=text("'{}'::text[]"), nullable=True)
    notes       = Column(Text, nullable=True)
    
    # Relationships
    user = relationship("User", backref="saved_sites")
    site = relationship("KitsaSite")
