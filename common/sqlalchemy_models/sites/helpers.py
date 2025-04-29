from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Numeric, Enum
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone


from common.sqlalchemy_models.base_class import Base


class SiteConditions(Base):
    """Maps sites to conditions for efficient filtering and querying"""
    __tablename__ = 'site_conditions'
    __table_args__ = (
        UniqueConstraint('site_id', 'condition_name', name='uq_site_conditions'),
        {'schema': 'sites'}
    )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id         = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True)
    condition_name  = Column(String(255), nullable=False, index=True)
    normalized_name = Column(String(255), nullable=False, index=True)
    trial_count     = Column(Integer)  # How many trials at this site with this condition
    
    # Relationship
    site = relationship("KitsaSite", back_populates="site_conditions", passive_deletes=True)

class SiteSponsors(Base):
    """Maps sites to sponsors for efficient filtering and querying"""
    __tablename__ = 'site_sponsors'
    __table_args__ = (
        UniqueConstraint('site_id', 'sponsor_name', name='uq_site_sponsors'),
        {'schema': 'sites'}
    )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id         = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True)
    sponsor_name    = Column(String(255), nullable=False, index=True)
    normalized_name = Column(String(255), nullable=False, index=True)
    agency_class    = Column(String(50))  # Industry, NIH, etc.
    trial_count     = Column(Integer)  # How many trials at this site with this sponsor
    
    # Relationship
    site = relationship("KitsaSite", back_populates="site_sponsors", passive_deletes=True)


class FeaturedSite(Base):
    """Sites featured on the platform home page and other promotional locations"""
    __tablename__ = 'featured_sites'
    __table_args__ = (
        UniqueConstraint('site_id', name='uq_sites_featured_sites'),
        {'schema': 'sites'}
    )    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    site_id = Column(BigInteger, ForeignKey('sites.sites.id'), nullable=False, index=True)
    
    # Feature details
    title           = Column(String(255), nullable=True)  # Custom title to display (falls back to site name if null)
    description     = Column(Text, nullable=True)   # Custom description for the feature
    feature_type    = Column(String(50), nullable=False, default='standard')  # 'standard', 'spotlight', 'partner', etc.
    
    # Display options
    display_order       = Column(Integer, nullable=False, default=1)  # Order in which to display (lower numbers first)
    highlight_color     = Column(String(30), nullable=True)  # Optional color for highlighting
    custom_image_url    = Column(String(255), nullable=True)  # Custom image URL (falls back to site image if null)
    
    # Status and scheduling
    is_active           = Column(Boolean, nullable=False, default=True)
    start_date          = Column(DateTime(timezone=True), nullable=True)  # When to start showing
    end_date            = Column(DateTime(timezone=True), nullable=True)    # When to stop showing

    # Additional metadata
    metadata            = Column(JSONB, nullable=True)  # For any additional display options

    # Relationships
    site                = relationship("KitsaSite", back_populates="featured_listings", uselist=False, passive_deletes=True)
    
