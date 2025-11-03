import uuid
from sqlalchemy                             import Column, String,ForeignKey, Boolean, Integer, Numeric, Text, UniqueConstraint, Float, ARRAY, JSON, DateTime, func, BigInteger, Enum,Date
from sqlalchemy.dialects                    import postgresql
from sqlalchemy.orm import relationship
from common.sqlalchemy_models.base_class import Base
import enum


class PreScreeningStatus(enum.Enum):
    DRAFT       = "draft"
    IN_PROGRESS = "in_progress"
    IN_REVIEW   = "in_review"
    APPROVED    = "approved"
    FINALIZED   = "finalized"
    ARCHIVED    = "archived"



class MyPreScreening(Base):
    __tablename__ = "my_pre_screening"
    __table_args__ = (
        UniqueConstraint('pre_screening_uq_id', name='uq_my_pre_screening_uq_id'),
        {'schema': 'smart_match'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    pre_screening_uq_id         = Column(String(16), nullable=False, unique=True)
    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    protocol_version_name       = Column(String(100), nullable=False)
    status                      = Column(Enum(PreScreeningStatus, values_callable=lambda x: [e.value for e in x], schema='smart_match'), nullable=False, default="draft")
    tags                        = Column(ARRAY(String), server_default='{}')
    notes                       = Column(Text) 

    # Relationships
    trial_info                  = relationship("PreScreeningTrialInfo", back_populates="pre_screening", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    eligibilitys_weight        = relationship("PreScreeningEligibilitiesWeight", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    smart_matches               = relationship("SmartMatch", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    smart_match_details         = relationship("SmartMatchDetails", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    smart_match_jobs            = relationship("SmartMatchJobs", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    smart_match_relevant_info   = relationship("SmartMatchRelevantInfo", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    smart_match_status          = relationship("SmartMatchStatus", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    smart_match_facility        = relationship("SmartMatchFacility", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    llm_results                 = relationship("LlmResults", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    interim_local_code          = relationship("SmartMatchInterimLocalCode", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    interim_global_code         = relationship("SmartMatchInterimGlobalCode", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    trial_volunteer_details     = relationship("SmartMatchTrialVolunteerDetails", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    ie_sources                  = relationship("IESource", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    ie_splits                   = relationship("KitsaIESplit", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    ie_query_mappings           = relationship("IEQueryMapping", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    ie_interim_global_codes     = relationship("IEInterimGlobalCode", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)
    ie_interim_local_codes      = relationship("IEInterimLocalCode", back_populates="pre_screening", cascade="all, delete-orphan", passive_deletes=True)

    @classmethod
    def generate_pre_screening_id(cls):
        """Generate a unique pre-screening ID"""
        return f"KSM-{uuid.uuid4().hex[:8].upper()}"
    # Relationships


    
class PreScreeningTrialInfo(Base):
    __tablename__ = "pre_screening_trial_info"
    __table_args__ = (
        UniqueConstraint('trial_id', name='uq_pre_screening_trial_info'),
        {'schema': 'smart_match'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    trial_id                = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False, unique=True)

    # Trial information
    trial_title             = Column(String(512))
    conditions              = Column(ARRAY(String))
    background_scientific   = Column(Text)
    trial_rationale         = Column(Text)
    trial_constraints       = Column(Text)
    target_demographic      = Column(postgresql.JSONB, server_default='{}')  # Age range, gender, etc.
    sponsors                = Column(ARRAY(String(100)), server_default='{}')  # List of sponsors
    # Additional trial metadata
    primary_indication      = Column(String(255))
    study_phase             = Column(String(50))  # Phase I, II, III, IV
    study_type              = Column(String(100))  # Interventional, Observational
    intervention_model      = Column(String(100))  # Parallel, Crossover, Single Group
    primary_purpose         = Column(String(255))  # Treatment, Prevention, Diagnostic
    study_design            = Column(postgresql.JSONB, default={})  # Study design (e.g., Randomized, Observational)
    
    # Relationships
    pre_screening           = relationship("MyPreScreening", back_populates="trial_info", passive_deletes=True)


class PreScreeningEligibilitiesWeight(Base):
    __tablename__ = 'pre_screening_eligibilities_weight'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'version_id', 'criteria_type', 'criteria_id', name='uq_pre_screening_eligibilities_weight'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, primary_key=True)
    criteria_type               = Column(String(50), primary_key=True)
    criteria_id                 = Column(Integer, primary_key=True)
    criteria_text               = Column(Text)
    criteria_weight             = Column(Float)

    # Relationships 
    pre_screening               = relationship("MyPreScreening", back_populates="eligibilitys_weight", passive_deletes=True)
    
class PreScreeningStudies(Base):
    __tablename__ = "pre_screening_studies"
    __table_args__ = (UniqueConstraint('trial_id', 'version_id', name='uq_pre_screening_studies'), {'schema': 'schema'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)

    trial_display_name          = Column(String(255))

    study_first_submitted_date  = Column(Date)
    start_date                  = Column(Date)
    completion_date_type        = Column(String(50))
    completion_date             = Column(Date)
    target_duration             = Column(String(100))
    study_type                  = Column(String(100))
    acronym                     = Column(String(50))
    brief_title                 = Column(String(512))
    official_title              = Column(String(1000))
    overall_status              = Column(String(100))
    phase                       = Column(String(50))
    enrollment                  = Column(Integer)
    enrollment_type             = Column(String(50))
    source                      = Column(String(255))
    limitations_and_caveats     = Column(String(1000))
    number_of_arms              = Column(Integer)
    number_of_groups            = Column(Integer)
    why_stopped                 = Column(String(500))
    has_expanded_access         = Column(Boolean)
    is_fda_regulated_drug       = Column(Boolean)
    is_fda_regulated_device     = Column(Boolean)
    is_unapproved_device        = Column(Boolean)
    source_class                = Column(String(100))
    trial_status                = Column(String(100))
    status                      = Column(String(100))

    notes                       = Column(String(2000))
    tags                        = Column(ARRAY(String), server_default='{}')

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}