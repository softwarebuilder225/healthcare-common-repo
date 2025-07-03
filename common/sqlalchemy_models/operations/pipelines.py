import enum

from sqlalchemy             import ARRAY, BigInteger, Column, String, DateTime, Integer, UniqueConstraint, ForeignKey, Enum, Boolean
from sqlalchemy.orm         import relationship
from sqlalchemy.dialects.postgresql import JSONB

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.user.user import User     # required for the relationship to User model


# Enums for pipeline operations
class PipelineRunStatus(enum.Enum):
    initiated = "initiated"
    queued = "queued" 
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    timeout = "timeout"


class PipelineStageStatus(enum.Enum):
    pending = "pending"
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"
    cancelled = "cancelled"
    timeout = "timeout"


class RecurringScheduleType(enum.Enum):
    interval = "interval"      # Every X minutes/hours/days
    cron = "cron"             # Cron expression
    daily = "daily"           # Daily at specific time
    weekly = "weekly"         # Weekly on specific days
    monthly = "monthly"       # Monthly on specific dates
    manual = "manual"         # Triggered manually


class RecurringRunStatus(enum.Enum):
    active = "active"
    paused = "paused"
    disabled = "disabled"
    expired = "expired"


class KitsaOperationsPipelineDefinition(Base):
    __tablename__ = 'kitsa_operations_pipeline_definition'
    __table_args__ = (
        UniqueConstraint('pipeline_id', name='uq_kitsa_operations_pipeline_definition'), 
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger , primary_key=True, autoincrement=True)
    pipeline_id         = Column(String     , nullable=False)  # Groups all stages of the same pipeline
    pipeline_name       = Column(String     , nullable=False)

    resource_config     = Column(JSONB      , nullable=False, server_default='{}')

    stage_definitions   = relationship("KitsaOperationsPipelineStageDefinition", back_populates="pipeline_definition", cascade="all, delete-orphan")


class KitsaOperationsPipelineStageDefinition(Base):
    __tablename__ = 'kitsa_operations_pipeline_stage_definition'
    __table_args__ = (
        UniqueConstraint('pipeline_id', 'stage_id', name='uq_kitsa_operations_pipeline_stage_definition'), 
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger , primary_key=True, autoincrement=True)
    pipeline_id         = Column(String     , ForeignKey('kitsa.kitsa_operations_pipeline_definition.pipeline_id'), nullable=False)
    stage_id            = Column(String     , nullable=False)  # Unique identifier for this specific stage
    stage_name          = Column(String     , nullable=False)  # Human readable stage name

    display_order       = Column(Integer    , nullable=False, server_default='1')
    stage_description   = Column(String     , nullable=True)
    details             = Column(JSONB      , nullable=False, server_default='{}')
    tags                = Column(ARRAY(String), nullable=False, server_default='{}')
    notes               = Column(String     , nullable=True)

    pipeline_definition = relationship("KitsaOperationsPipelineDefinition", back_populates="stage_definitions")


class KitsaOperationsPipelineRun(Base):
    __tablename__ = 'kitsa_operations_pipeline_run'
    __table_args__ = (
        {'schema': 'kitsa'}
    )

    id              = Column(BigInteger             , primary_key=True, autoincrement=True)
    pipeline_id     = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_definition.pipeline_id'), nullable=False)
    pipeline_name   = Column(String                 , nullable=False)

    # Link to recurring run if this was triggered by a schedule
    recurring_run_id = Column(BigInteger            , ForeignKey('kitsa.kitsa_operations_pipeline_recurring_run.id'), nullable=True)

    status      = Column(Enum(
                                PipelineRunStatus,
                                schema='kitsa',
                                name='kitsa_op_pl_run_pipeline_status'
                            ), nullable=False, default=PipelineRunStatus.initiated)
    started_at      = Column(DateTime(timezone=True), nullable=False)
    completed_at    = Column(DateTime(timezone=True), nullable=True)

    # User and team information
    run_owner       = Column(BigInteger             , ForeignKey("users.users.id", ondelete="SET NULL"), nullable=True)
    team_info       = Column(ARRAY(BigInteger)      , nullable=True)  # Array of user IDs

    # Trigger information
    run_config      = Column(JSONB                  , nullable=False, server_default='{}')  # Configuration used for this run
    run_summary     = Column(JSONB                  , nullable=False, server_default='{}')  # Overall run summary/stats
    run_count       = Column(Integer                , nullable=False, default=0)

    error_details   = Column(JSONB                  , nullable=True)   # High-level error information

    notify_on_failure   = Column(Boolean            , nullable=False, default=False)
    notify_on_success   = Column(Boolean            , nullable=False, default=False)

    tags            = Column(ARRAY(String)          , nullable=False, server_default='{}')
    notes           = Column(String                 , nullable=True)

    # Relationships
    run_details     = relationship("KitsaOperationsPipelineRunDetail", back_populates="pipeline_run", cascade="all, delete-orphan")
    recurring_run   = relationship("KitsaOperationsPipelineRecurringRun", back_populates="triggered_runs")


class KitsaOperationsPipelineRunDetail(Base):
    __tablename__ = 'kitsa_operations_pipeline_run_detail'
    __table_args__ = (
        UniqueConstraint('run_id', 'pipeline_stage_id', name='uq_kitsa_operations_pipeline_run_detail'), 
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    run_id              = Column(BigInteger             , ForeignKey('kitsa.kitsa_operations_pipeline_run.id', ondelete='CASCADE'), nullable=False)
    pipeline_stage_id   = Column(BigInteger             , ForeignKey('kitsa.kitsa_operations_pipeline_stage_definition.id'), nullable=False)
    pipeline_stage_key  = Column(String                 , nullable=False)
    pipeline_stage_name = Column(String                 , nullable=False)  # Human readable stage name

    stage_status        = Column(Enum(
                                        PipelineStageStatus,
                                        schema='kitsa',
                                        name='kitsa_op_pl_pipeline_run_detail_stage_status'
                                    ), nullable=False, default=PipelineStageStatus.pending)
    stage_order         = Column(Integer                , nullable=False)  # Execution order within the run

    started_at          = Column(DateTime(timezone=True), nullable=True)
    completed_at        = Column(DateTime(timezone=True), nullable=True)

    stage_run_config    = Column(JSONB                  , nullable=False, server_default='{}')  # Stage-specific configuration

    details             = Column(JSONB                  , nullable=False, server_default='{}')
    run_count           = Column(Integer                , nullable=False, default=0)
    notes               = Column(String                 , nullable=True)

    # Relationships
    pipeline_run        = relationship("KitsaOperationsPipelineRun", back_populates="run_details")


class KitsaOperationsPipelineRecurringRun(Base):
    __tablename__ = 'kitsa_operations_pipeline_recurring_run'
    __table_args__ = (
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    pipeline_id         = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_definition.pipeline_id'), nullable=False)
    recurring_run_name  = Column(String                 , nullable=False)

    # Schedule configuration
    schedule_type       = Column(Enum(
                                        RecurringScheduleType,
                                        schema='kitsa',
                                        name='kitsa_op_pl_recurring_run_schedule_type'
                                    ), nullable=False)
    schedule_expression = Column(String                 , nullable=False)  # Cron expression, interval string, etc.
    schedule_config     = Column(JSONB                  , nullable=False, server_default='{}')  # Additional schedule details

    # Status and timing
    status              = Column(Enum(
                                        RecurringRunStatus,
                                        schema='kitsa',
                                        name='kitsa_op_pl_recurring_run_status'
                                    ), nullable=False, default=RecurringRunStatus.active)
    last_run_time       = Column(DateTime(timezone=True), nullable=True)

    # Validity period
    start_date          = Column(DateTime(timezone=True), nullable=True)  # When to start scheduling
    end_date            = Column(DateTime(timezone=True), nullable=True)  # When to stop scheduling

    # Owner and team information
    run_owner           = Column(BigInteger             , ForeignKey("users.users.id", ondelete="SET NULL"), nullable=True)
    team_info           = Column(ARRAY(BigInteger)      , nullable=True)  # Array of user IDs

    # Default configuration for all runs
    default_run_config  = Column(JSONB                  , nullable=False, server_default='{}')  # Default configuration for runs

    # Execution statistics
    total_runs          = Column(Integer                , nullable=False, default=0)
    successful_runs     = Column(Integer                , nullable=False, default=0)
    failed_runs         = Column(Integer                , nullable=False, default=0)

    # Failure handling
    max_failures        = Column(Integer                , nullable=True)  # Max consecutive failures before auto-disable
    notify_on_failure   = Column(Boolean                , nullable=False, default=True)
    notification_config = Column(JSONB                  , nullable=False, server_default='{}')  # Email, Slack, etc.
    team_info           = Column(ARRAY(BigInteger)      , nullable=True)  # Array of user IDs

    tags                = Column(ARRAY(String)          , nullable=False, server_default='{}')
    notes               = Column(String                 , nullable=True)

    triggered_runs      = relationship("KitsaOperationsPipelineRun", back_populates="recurring_run")
