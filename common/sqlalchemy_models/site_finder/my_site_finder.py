from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship
from sqlalchemy.dialects    import postgresql
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
import uuid

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.site_finder.enum import SiteFinderStatus, SiteStatus
from common.sqlalchemy_models.protocol.chat import Conversation


class MySiteFinder(Base):
    __tablename__ = "my_site_finder"
    __table_args__ = (
        UniqueConstraint('site_finder_uq_id', name='uq_site_finder_my_site_finder'),
        {'schema': 'site_finder'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_finder_uq_id       = Column(String(16), nullable=False, unique=True)
    org_id                  = Column(BigInteger, nullable=False)
    trial_id                = Column(String(255), nullable=False)
    version_name            = Column(String(100), nullable=False)
    status                  = Column(Enum(SiteFinderStatus, values_callable=lambda x: [e.value for e in x], schema='site_finder'), nullable=False, default="in_progress")

    tags                    = Column(ARRAY(String), server_default='{}')
    notes                   = Column(Text)

    # Relationships
    site_trial_info         = relationship("SiteFinderTrialInfo", back_populates="site_finders", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    site_finder_sites       = relationship("MySiteFinderSites", back_populates="site_finders", cascade="all, delete-orphan", passive_deletes=True)
    site_agent_result       = relationship("SiteAgentResults", back_populates="site_finders", cascade="all, delete-orphan", passive_deletes=True)

    @classmethod
    def generate_site_finder_id(cls):
        """Generate a unique site finder ID"""
        return f"KP-{uuid.uuid4().hex[:8].upper()}"


class SiteFinderTrialInfo(Base):
    __tablename__ = "site_finder_trial_info"
    __table_args__ = (
        UniqueConstraint('site_finder_id', name='uq_site_finder_trial_info'),
        {'schema': 'site_finder'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_finder_id          = Column(BigInteger, ForeignKey('site_finder.my_site_finder.id', ondelete="CASCADE"), nullable=False, unique=True)

    # Trial information
    trial_title             = Column(String(512))
    conditions              = Column(ARRAY(String))
    background_scientific   = Column(Text)
    trial_rationale         = Column(Text)
    trial_constraints       = Column(Text)
    target_demographic      = Column(JSONB)  # Age range, gender, etc.
    
    # Additional trial metadata
    primary_indication      = Column(String(255))
    study_phase             = Column(String(50))  # Phase I, II, III, IV
    study_type              = Column(String(100))  # Interventional, Observational
    intervention_model      = Column(String(100))  # Parallel, Crossover, Single Group
    primary_purpose         = Column(String(255))  # Treatment, Prevention, Diagnostic
    study_design            = Column(JSONB, default={})  # Study design (e.g., Randomized, Observational)
    
    # Relationships
    site_finders            = relationship("MySiteFinder", back_populates="site_trial_info", passive_deletes=True)



class MySiteFinderSites(Base):
    __tablename__ = "my_site_finder_sites"
    __table_args__ = (
        UniqueConstraint('site_finder_id', 'site_id', name='uq_site_finder_sites'),
        {'schema': 'site_finder'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_finder_id          = Column(BigInteger, ForeignKey('site_finder.my_site_finder.id', ondelete="CASCADE"), nullable=False)
    site_id                 = Column(BigInteger, ForeignKey('sites.sites.id', ondelete="CASCADE"), nullable=False)

    status                  = Column(Enum(SiteStatus, values_callable=lambda x: [e.value for e in x], schema='site_finder'), nullable=False, default=SiteStatus.ACTIVE)
    tags                    = Column(ARRAY(String), server_default='{}')
    notes                   = Column(Text)

    # Relationships
    site_finders            = relationship("MySiteFinder", back_populates="site_finder_sites", passive_deletes=True)
    site                    = relationship("KitsaSite", back_populates="site_finder_sites", passive_deletes=True)


class SiteAgentResults(Base):
    __tablename__ = "site_agent_results"
    __table_args__ = (
        UniqueConstraint("site_finder_id", "conversation_id", "site_id", name='uq_site_agent_results'),
        {'schema': 'site_finder'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    site_finder_id          = Column(BigInteger, ForeignKey('site_finder.my_site_finder.id', ondelete="CASCADE"), nullable=False)
    conversation_id         = Column(BigInteger, ForeignKey("protocol.conversations.id", ondelete="CASCADE"), nullable=False)
    site_id                 = Column(BigInteger, ForeignKey('sites.sites.id', ondelete="CASCADE"), nullable=False)

    # Relationships
    site_finders            = relationship("MySiteFinder", back_populates="site_agent_result", passive_deletes=True)
    conversation            = relationship("Conversation", back_populates="site_agent_result", passive_deletes=True)
    site                    = relationship("KitsaSite", back_populates="site_agent_result", passive_deletes=True)


