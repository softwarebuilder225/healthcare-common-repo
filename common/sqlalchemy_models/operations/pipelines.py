from typing                 import Any, Dict
from datetime               import datetime, date
import uuid
import enum

from sqlalchemy             import ARRAY, BigInteger, Column, String, DateTime, Integer, UniqueConstraint, ForeignKey, Enum, Boolean
from sqlalchemy.orm         import relationship
from sqlalchemy.dialects.postgresql import JSONB

from common.sqlalchemy_models.base_class import Base


# Enums for pipeline operations
class PipelineRunStatus(enum.Enum):
    INITIATED = "initiated"
    QUEUED = "queued" 
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class PipelineStageStatus(enum.Enum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class RecurringScheduleType(enum.Enum):
    INTERVAL = "interval"      # Every X minutes/hours/days
    CRON = "cron"             # Cron expression
    DAILY = "daily"           # Daily at specific time
    WEEKLY = "weekly"         # Weekly on specific days
    MONTHLY = "monthly"       # Monthly on specific dates
    MANUAL = "manual"         # Triggered manually


class RecurringRunStatus(enum.Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    DISABLED = "disabled"
    EXPIRED = "expired"


class KitsaOperationsPipelineDefinition(Base):
    __tablename__ = 'kitsa_operations_pipeline_definition'
    __table_args__ = (
        UniqueConstraint('pipeline_id', 'pipeline_stage_id', name='uq_kitsa_operations_pipeline_definition'), 
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger , primary_key=True, autoincrement=True)
    pipeline_id         = Column(String     , nullable=False)  # Groups all stages of the same pipeline
    pipeline_name       = Column(String     , nullable=False)
    pipeline_stage_id   = Column(String     , nullable=False)  # Unique identifier for this specific stage
    pipeline_stage      = Column(String     , nullable=False)  # Human readable stage name

    display_order       = Column(Integer    , nullable=False, server_default='1')
    stage_description   = Column(String     , nullable=True)
    
    # Owner and team information
    created_by          = Column(BigInteger , ForeignKey("users.users.id", ondelete="SET NULL"), nullable=True)
    updated_by          = Column(BigInteger , ForeignKey("users.users.id", ondelete="SET NULL"), nullable=True)
    
    details             = Column(JSONB      , nullable=False, server_default='{}')
    tags                = Column(ARRAY(String), nullable=False, server_default='{}')
    notes               = Column(String     , nullable=True)
    resource_config     = Column(JSONB      , nullable=False, server_default='{}')

    # Relationships
    created_by_user     = relationship("User", foreign_keys=[created_by], post_update=True)
    updated_by_user     = relationship("User", foreign_keys=[updated_by], post_update=True)

    @classmethod
    def generate_pipeline_id(cls):
        """Generate a unique pipeline ID"""
        return f"PL-{uuid.uuid4().hex[:12].upper()}"

    @classmethod
    def generate_stage_id(cls):
        """Generate a unique stage ID"""
        return f"PS-{uuid.uuid4().hex[:12].upper()}"


class KitsaOperationsPipelineRun(Base):
    __tablename__ = 'kitsa_operations_pipeline_run'
    __table_args__ = (
        UniqueConstraint('run_id', name='uq_kitsa_operations_pipeline_run'), 
        {'schema': 'kitsa'}
    )

    id              = Column(BigInteger             , primary_key=True, autoincrement=True)
    run_id          = Column(String                 , nullable=False, unique=True)
    pipeline_id     = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_definition.pipeline_id'), nullable=False)
    pipeline_name   = Column(String                 , nullable=False)
    
    # Link to recurring run if this was triggered by a schedule
    recurring_run_id = Column(String               , ForeignKey('kitsa.kitsa_operations_pipeline_recurring_run.recurring_run_id'), nullable=True)
    
    run_status      = Column(Enum(PipelineRunStatus, schema='kitsa'), nullable=False, default=PipelineRunStatus.INITIATED)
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
    
    tags            = Column(ARRAY(String)          , nullable=False, server_default='{}')
    notes           = Column(String                 , nullable=True)

    # Relationships
    run_details     = relationship("KitsaOperationsPipelineRunDetail", back_populates="pipeline_run", cascade="all, delete-orphan")
    owner_user      = relationship("User", foreign_keys=[run_owner], post_update=True)
    recurring_run   = relationship("KitsaOperationsPipelineRecurringRun", back_populates="triggered_runs")

    @classmethod
    def generate_run_id(cls):
        """Generate a unique run ID for pipeline execution"""
        return f"PR-{uuid.uuid4().hex[:16].upper()}"


class KitsaOperationsPipelineRunDetail(Base):
    __tablename__ = 'kitsa_operations_pipeline_run_detail'
    __table_args__ = (
        UniqueConstraint('run_id', 'pipeline_stage_id', name='uq_kitsa_operations_pipeline_run_detail'), 
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    run_id              = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_run.run_id', ondelete='CASCADE'), nullable=False)
    pipeline_stage_id   = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_definition.pipeline_stage_id'), nullable=False)
    pipeline_stage      = Column(String                 , nullable=False)  # Human readable stage name
    
    stage_status        = Column(Enum(PipelineStageStatus, schema='kitsa'), nullable=False, default=PipelineStageStatus.PENDING)
    stage_order         = Column(Integer                , nullable=False)  # Execution order within the run
    
    started_at          = Column(DateTime(timezone=True), nullable=True)
    completed_at        = Column(DateTime(timezone=True), nullable=True)
    
    # Stage owner/executor
    stage_config        = Column(JSONB                  , nullable=False, server_default='{}')  # Stage-specific configuration
    execution_logs      = Column(JSONB                  , nullable=False, server_default='{}')  # Detailed execution logs
    stage_output        = Column(JSONB                  , nullable=False, server_default='{}')  # Stage output/results
    error_details       = Column(JSONB                  , nullable=True)   # Stage-specific error details
    
    run_count           = Column(Integer                , nullable=False, default=0)
    retry_count         = Column(Integer                , nullable=False, default=0)
    
    notes               = Column(String                 , nullable=True)

    # Relationships
    pipeline_run        = relationship("KitsaOperationsPipelineRun", back_populates="run_details")


class KitsaOperationsPipelineRecurringRun(Base):
    __tablename__ = 'kitsa_operations_pipeline_recurring_run'
    __table_args__ = (
        UniqueConstraint('recurring_run_id', name='uq_kitsa_operations_pipeline_recurring_run'), 
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    recurring_run_id    = Column(String                 , nullable=False, unique=True)
    pipeline_id         = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_definition.pipeline_id'), nullable=False)
    pipeline_name       = Column(String                 , nullable=False)
    
    # Schedule configuration
    schedule_type       = Column(Enum(RecurringScheduleType, schema='kitsa'), nullable=False)
    schedule_expression = Column(String                 , nullable=False)  # Cron expression, interval string, etc.
    schedule_config     = Column(JSONB                  , nullable=False, server_default='{}')  # Additional schedule details
    
    # Status and timing
    status              = Column(Enum(RecurringRunStatus, schema='kitsa'), nullable=False, default=RecurringRunStatus.ACTIVE)
    next_run_time       = Column(DateTime(timezone=True), nullable=True)
    last_run_time       = Column(DateTime(timezone=True), nullable=True)
    
    # Validity period
    start_date          = Column(DateTime(timezone=True), nullable=True)  # When to start scheduling
    end_date            = Column(DateTime(timezone=True), nullable=True)  # When to stop scheduling
    
    # Owner and team information
    created_by          = Column(BigInteger             , ForeignKey("users.users.id", ondelete="SET NULL"), nullable=True)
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
    current_failures    = Column(Integer                , nullable=False, default=0)
    notify_on_failure   = Column(Boolean                , nullable=False, default=True)
    notification_config = Column(JSONB                  , nullable=False, server_default='{}')  # Email, Slack, etc.
    
    tags                = Column(ARRAY(String)          , nullable=False, server_default='{}')
    notes               = Column(String                 , nullable=True)

    # Relationships
    created_by_user     = relationship("User", foreign_keys=[created_by], post_update=True)
    owner_user          = relationship("User", foreign_keys=[run_owner], post_update=True)
    triggered_runs      = relationship("KitsaOperationsPipelineRun", back_populates="recurring_run")
    stage_configs       = relationship("KitsaOperationsPipelineRecurringStageConfig", back_populates="recurring_run", cascade="all, delete-orphan")

    @classmethod
    def generate_recurring_run_id(cls):
        """Generate a unique recurring run ID"""
        return f"RR-{uuid.uuid4().hex[:16].upper()}"


class KitsaOperationsPipelineRecurringStageConfig(Base):
    __tablename__ = 'kitsa_operations_pipeline_recurring_stage_config'
    __table_args__ = (
        UniqueConstraint('recurring_run_id', 'pipeline_stage_id', name='uq_kitsa_operations_pipeline_recurring_stage_config'), 
        {'schema': 'kitsa'}
    )

    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    recurring_run_id    = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_recurring_run.recurring_run_id', ondelete='CASCADE'), nullable=False)
    pipeline_stage_id   = Column(String                 , ForeignKey('kitsa.kitsa_operations_pipeline_definition.pipeline_stage_id'), nullable=False)
    pipeline_stage      = Column(String                 , nullable=False)  # Human readable stage name
    
    # Stage-specific recurring configuration
    stage_config        = Column(JSONB                  , nullable=False, server_default='{}')  # Stage-specific configuration for recurring runs
    is_enabled          = Column(Boolean                , nullable=False, default=True)  # Can disable specific stages
    stage_order         = Column(Integer                , nullable=False)  # Execution order within the pipeline
    
    # Stage-specific retry and timeout settings
    max_retries         = Column(Integer                , nullable=False, default=0)
    timeout_minutes     = Column(Integer                , nullable=True)  # Stage timeout in minutes
    
    # Stage-specific notification settings
    notify_on_failure   = Column(Boolean                , nullable=False, default=False)
    notify_on_success   = Column(Boolean                , nullable=False, default=False)
    
    tags                = Column(ARRAY(String)          , nullable=False, server_default='{}')
    notes               = Column(String                 , nullable=True)

    # Relationships
    recurring_run       = relationship("KitsaOperationsPipelineRecurringRun", back_populates="stage_configs")
