from sqlalchemy import Column, String, Integer, BigInteger, ForeignKey, Text, DateTime, Enum
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import relationship
from sqlalchemy.sql import text

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.my_trials._agent.enum import (
    AgentJobType, AgentJobStatus, AgentJobStepStatus, AgentJobStepStage
)


class AgentJob(Base):
    """
    Generic agent job — tracks a multi-step generation run end-to-end.
    Supports both new document generation (GENERATE_NEW_DOC) and
    surgical patching of an existing document (PATCH_EXISTING_DOC).
    checkpoint_data enables resumability if the job is interrupted.
    """
    __tablename__ = "agent_jobs"
    __table_args__ = {'schema': 'my_trials'}

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id      = Column(BigInteger, ForeignKey("my_trials.my_trial_deliverables.id", ondelete="CASCADE"), nullable=False)
    conversation_id     = Column(BigInteger, ForeignKey("my_trials.conversations.id", ondelete="SET NULL"), nullable=True)

    job_type            = Column(Enum(AgentJobType, values_callable=lambda x: [e.value for e in x], schema="my_trials", create_type=False), nullable=False)
    status              = Column(Enum(AgentJobStatus, values_callable=lambda x: [e.value for e in x], schema="my_trials", create_type=False), nullable=False, server_default="pending")
    current_stage       = Column(Enum(AgentJobStepStage, values_callable=lambda x: [e.value for e in x], schema="my_trials", create_type=False), nullable=True)

    total_steps         = Column(Integer, default=0)
    completed_steps     = Column(Integer, default=0)

    plan                = Column(postgresql.JSONB, server_default=text("'[]'::jsonb"))
    result              = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    checkpoint_data     = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    error_message       = Column(Text, nullable=True)

    started_at          = Column(DateTime(timezone=True), nullable=True)
    completed_at        = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    steps               = relationship("AgentJobStep", back_populates="job", cascade="all, delete-orphan", passive_deletes=True)


class AgentJobStep(Base):
    """
    Individual step within an agent job.
    Each step maps to one agent run (planning, per-section generation, review, etc.).
    thinking_steps and tool_calls are persisted as JSONB arrays so the full
    reasoning trace is available for debugging and resumability.
    """
    __tablename__ = "agent_job_steps"
    __table_args__ = {'schema': 'my_trials'}

    id                  = Column(BigInteger, primary_key=True, autoincrement=True)
    job_id              = Column(BigInteger, ForeignKey("my_trials.agent_jobs.id", ondelete="CASCADE"), nullable=False)

    stage               = Column(Enum(AgentJobStepStage, values_callable=lambda x: [e.value for e in x], schema="my_trials", create_type=False), nullable=False)
    step_name           = Column(String(255), nullable=False)
    step_index          = Column(Integer, nullable=False)
    status              = Column(Enum(AgentJobStepStatus, values_callable=lambda x: [e.value for e in x], schema="my_trials", create_type=False), nullable=False, server_default="pending")

    input_data          = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    output_data         = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    thinking_steps      = Column(postgresql.JSONB, server_default=text("'[]'::jsonb"))
    tool_calls          = Column(postgresql.JSONB, server_default=text("'[]'::jsonb"))
    error_message       = Column(Text, nullable=True)

    started_at          = Column(DateTime(timezone=True), nullable=True)
    completed_at        = Column(DateTime(timezone=True), nullable=True)

    # Relationship
    job                 = relationship("AgentJob", back_populates="steps", passive_deletes=True)



