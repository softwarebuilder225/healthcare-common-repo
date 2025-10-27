from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pgvector.sqlalchemy import Vector
from datetime import datetime, timezone
import enum
import uuid

from common.sqlalchemy_models.base_class import Base


# -------------------------------------------------------------------------
# Enums
# -------------------------------------------------------------------------

class MyTrialsStatus(enum.Enum):
    DRAFT       = "draft"
    IN_PROGRESS = "in_progress"
    IN_REVIEW   = "in_review"
    APPROVED    = "approved"
    FINALIZED   = "finalized"
    ARCHIVED    = "archived"



# -------------------------------------------------------------------------
# Main Models
# -------------------------------------------------------------------------

class MyTrials(Base):
    __tablename__ = "my_trials"
    __table_args__ = (
        UniqueConstraint('my_trials_uq_id', name='uq_kitsa_my_trials'),
        {'schema': 'kitsa'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_uq_id          = Column(String(16), nullable=False, unique=True)
    org_id                  = Column(BigInteger, nullable=False)
    trial_id                = Column(String(255), nullable=False)
    my_trials_version_name   = Column(String(100), nullable=False)
    status                  = Column(Enum(MyTrialsStatus, values_callable=lambda x: [e.value for e in x], schema='kitsa'), nullable=False, default="draft")

    tags                    = Column(ARRAY(String), server_default='{}')
    notes                   = Column(Text)

    # Relationships
    trial_info              = relationship("MyTrialsInfo", back_populates="my_trials", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    documents               = relationship("MyTrialsDocuments", back_populates="my_trials", cascade="all, delete-orphan", passive_deletes=True)
    team_members            = relationship("MyTrialsTeamMember", back_populates="my_trials", cascade="all, delete-orphan", passive_deletes=True)
    
    @classmethod
    def generate_my_trials_id(cls):
        """Generate a unique my trials ID"""
        return f"MT-{uuid.uuid4().hex[:8].upper()}"


class MyTrialsInfo(Base):
    __tablename__ = "my_trials_trial_info"
    __table_args__ = (
        UniqueConstraint('my_trials_id', name='uq_my_trials_trial_info'),
        {'schema': 'kitsa'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_id             = Column(BigInteger, ForeignKey('kitsa.my_trials.id', ondelete="CASCADE"), nullable=False, unique=True)

    # Trial information
    trial_title             = Column(String(512))
    conditions              = Column(ARRAY(String))
    trial_info              = Column(Text)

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
    my_trials = relationship("MyTrials", back_populates="trial_info", passive_deletes=True)



class MyTrialsDocuments(Base):
    __tablename__ = "my_trials_documents"
    __table_args__ = (
        UniqueConstraint('my_trials_id', 'file_name', name='uq_my_trials_document'),
        {'schema': 'kitsa'}
    )
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_id = Column(BigInteger, ForeignKey('kitsa.my_trials.id', ondelete="CASCADE"), nullable=False)
    document_type = Column(String(20), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)  # S3 path or similar
    file_size = Column(BigInteger)
    mime_type = Column(String(100))
    
    # Metadata
    description = Column(Text)
    
    # Processing status
    is_processed = Column(Boolean, default=False)
    processed_at = Column(DateTime(timezone=True))
    extracted_content = Column(Text)  # Extracted text for search/AI
    additional_metadata = Column(JSONB)  # Additional metadata from processing
    
    # Relationships
    my_trials = relationship("MyTrials", back_populates="documents", passive_deletes=True)



class MyTrialsTeamMember(Base):
    __tablename__ = "my_trials_team_members"
    __table_args__ = (
        UniqueConstraint('my_trials_id', 'user_id', name='uq_my_trials_team_member'),
        {'schema': 'kitsa'}
    )
    
    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    my_trials_id         = Column(BigInteger, ForeignKey('kitsa.my_trials.id', ondelete="CASCADE"), nullable=False)
    user_id             = Column(BigInteger, ForeignKey('users.users.id', ondelete="CASCADE"), nullable=False)
    role                = Column(String(100), nullable=False)
    # Permissions
    can_edit            = Column(Boolean, nullable=False, default=False)
    can_manage_team     = Column(Boolean, nullable=False, default=False)

    # Relationships
    my_trials = relationship("MyTrials", back_populates="team_members", passive_deletes=True)
    user = relationship("User", back_populates="my_trials_team_members", passive_deletes=True)
