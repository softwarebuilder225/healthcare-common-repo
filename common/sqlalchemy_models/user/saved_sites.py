from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Table, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timezone
import uuid

from common.sqlalchemy_models.base_class import Base

# Association table for saved site tags
saved_site_tag_association = Table(
    'saved_site_tag_association', 
    Base.metadata,
    Column('saved_site_id', BigInteger, ForeignKey('users.user_saved_sites.id', ondelete="CASCADE"), primary_key=True),
    Column('tag_id', BigInteger, ForeignKey('users.saved_site_tags.id', ondelete="CASCADE"), primary_key=True),
    schema='users'
)

class SavedSiteGroup(Base):
    """Groups for organizing saved sites"""
    __tablename__ = "saved_site_groups"
    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_users_saved_site_groups_name'),
        {'schema': 'users'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), 
                         onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user = relationship("User", backref="saved_site_groups")
    saved_sites = relationship("UserSavedSite", back_populates="group")

class SavedSiteTag(Base):
    """Tags for saved sites"""
    __tablename__ = "saved_site_tags"
    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_users_saved_site_tags_name'),
        {'schema': 'users'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    color = Column(String(50), nullable=True)  # Optional color for UI display
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user = relationship("User", backref="saved_site_tags")
    saved_sites = relationship("UserSavedSite", secondary=saved_site_tag_association, back_populates="tags")

class UserSavedSite(Base):
    """Sites saved by users"""
    __tablename__ = "user_saved_sites"
    __table_args__ = (
        UniqueConstraint('user_id', 'site_id', name='uq_users_saved_sites_site'),
        {'schema': 'users'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False, index=True)
    site_id = Column(BigInteger, ForeignKey("sites.sites.id", ondelete="CASCADE"), nullable=False, index=True)
    group_id = Column(BigInteger, ForeignKey("users.saved_site_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    notes = Column(Text, nullable=True)
    is_favorite = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), 
                         onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    user = relationship("User", backref="saved_sites")
    site = relationship("KitsaSite")
    group = relationship("SavedSiteGroup", back_populates="saved_sites")
    tags = relationship("SavedSiteTag", secondary=saved_site_tag_association, back_populates="saved_sites")