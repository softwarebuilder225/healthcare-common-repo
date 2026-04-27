"""
CTGov Content Models - ClinicalTrials.gov content storage and embeddings

These models store processed content from ClinicalTrials.gov studies.
Content is deduplicated and shared across all tenants (no org_id).
"""

from sqlalchemy import Column, String, Integer, BigInteger, ForeignKey, Text, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql import text
from pgvector.sqlalchemy import Vector

from common.sqlalchemy_models.base_class import Base


# =========================================================================================
# CLINICALTRIALS.GOV CONTENT & EMBEDDINGS (Public, shared across all protocols/orgs)
# =========================================================================================

class CtgovContent(Base):
    """
    Stores processed content from ClinicalTrials.gov studies.
    One row per trial (nct_id). Shared across all tenants (no org_id).
    References the ctgov.studies table for the raw trial data.
    """
    __tablename__ = "ctgov_content"
    __table_args__ = (
        UniqueConstraint('nct_id', name='uq_ctgov_content_nct_id'),
        UniqueConstraint('source_content_hash', name='uq_ctgov_content_hash'),
        {'schema': 'my_trials'}
    )

    id                   = Column(BigInteger, primary_key=True, autoincrement=True)

    # Link to ctgov.studies table (in db_m database)
    nct_id               = Column(String(50), nullable=False, unique=True)

    # Full-text blob — kept for backward compat; per-chunk content lives in embeddings.text_content
    source_content_hash  = Column(String(64), nullable=False, unique=True)  # SHA-256 of content
    content              = Column(Text, nullable=False)
    summary              = Column(Text)  # AI-generated summary (optional)

    # Citation fields — denormalized for single-query citation assembly without a JOIN
    title                = Column(String(512))    # brief title from CTGov
    trial_title          = Column(String(1024))   # official/full title from CTGov
    completion_year      = Column(Integer)         # year from studies.completion_date

    # Filter metadata — dedicated columns for btree/GIN indexing
    # Also retained in additional_metadata JSONB for backward compat
    overall_status       = Column(String(50))     # RECRUITING, COMPLETED, TERMINATED, etc.
    study_type           = Column(String(50))     # Interventional, Observational, etc.
    phase_normalized     = Column(String(50))     # PHASE1, PHASE2, PHASE3, PHASE4,
                                                  # PHASE2_PHASE3, EARLY_PHASE1, NA
    has_results          = Column(Boolean, default=False)   # results_first_submitted_date IS NOT NULL
    primary_purpose      = Column(String(50))     # TREATMENT, PREVENTION, DIAGNOSTIC,
                                                  # SUPPORTIVE_CARE, SCREENING, etc.
    mesh_conditions      = Column(postgresql.ARRAY(String))   # from browse_conditions.mesh_term
    intervention_types   = Column(postgresql.ARRAY(String))   # e.g. ['Drug', 'Biological']
    sponsor_name         = Column(String(255))    # lead sponsor name
    sponsor_class        = Column(String(50))     # INDUSTRY, NIH, FED, OTHER_GOV, OTHER
    countries            = Column(postgresql.ARRAY(String))   # unique countries from facilities
    is_pivotal           = Column(Boolean, default=False)
    # Derived: phase_normalized IN ('PHASE3', 'PHASE2_PHASE3')
    #          AND primary_purpose = 'TREATMENT'
    #          AND enrollment >= 100

    # Legacy JSONB — kept for backward compat, not relied on for filtering
    additional_metadata  = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    embeddings           = relationship(
        "CtgovContentEmbedding",
        back_populates="ctgov_content",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class CtgovContentEmbedding(Base):
    """
    One row per chunk per trial. chunk_type distinguishes the 5 semantic sections.
    Unique constraint ensures exactly one embedding row per (trial, chunk_type).

    chunk_type values:
      'design_rationale'  — phase, design, arms, interventions, enrollment, masking
      'endpoints'         — primary and secondary outcome measures with time frames
      'eligibility'       — full inclusion/exclusion criteria block with demographics
      'results_and_safety'— stub when has_results=True; omitted otherwise
      'context'           — sponsor, countries, status, dates, secondary IDs
    """
    __tablename__ = "ctgov_content_embeddings"
    __table_args__ = (
        UniqueConstraint('ctgov_content_id', 'chunk_type',
                         name='uq_ctgov_content_embeddings_chunk'),
        {'schema': 'my_trials'}
    )

    id                   = Column(BigInteger, primary_key=True, autoincrement=True)
    ctgov_content_id     = Column(
        BigInteger,
        ForeignKey('my_trials.ctgov_content.id', ondelete="CASCADE"),
        nullable=False,
    )

    # Chunk identity — replaces the old embedding_type column
    chunk_type           = Column(String(50), nullable=False)

    # Per-chunk content
    chunk_index          = Column(Integer)             # reserved; unused (one row per type)
    text_content         = Column(Text, nullable=False) # the prose that was embedded
    content_hash         = Column(String(64))          # SHA-256(text_content) for incremental refresh
    content_token_length = Column(Integer)

    # Embedding provenance
    embedding_model      = Column(String(100))         # e.g. 'cohere.embed-v4:0'
    embedding_dim        = Column(Integer)             # e.g. 1536
    embedding            = Column(Vector(1536), nullable=False)

    # Relationships
    ctgov_content        = relationship(
        "CtgovContent",
        back_populates="embeddings",
        passive_deletes=True,
    )
