import enum

from sqlalchemy             import ARRAY, BigInteger, Column, String, DateTime, Integer, UniqueConstraint, ForeignKey, Enum, Boolean
from sqlalchemy.orm         import relationship
from sqlalchemy.dialects.postgresql import JSONB

from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.user.user import User     # required for the relationship to User model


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


class ParameterType(enum.Enum):
    TEXT = "text"
    NUMBER = "number"
    SELECT = "select"


class KitsaOperationsPipelineDefinition(Base):
    __tablename__ = 'pipelines_operations_pipeline_definition'
    __table_args__ = (
        UniqueConstraint('pipeline_id', name='uq_pipelines_operations_pipeline_definition'), 
        {'schema': 'pipelines'}
    )

    id                  = Column(BigInteger , primary_key=True, autoincrement=True)
    pipeline_id         = Column(String     , nullable=False)  # Groups all stages of the same pipeline
    pipeline_name       = Column(String     , nullable=False)
    ecs_params          = Column(String     , nullable=False)

    resource_config     = Column(JSONB      , nullable=False, server_default='{}')

    stage_definitions   = relationship("KitsaOperationsPipelineStageDefinition", back_populates="pipeline_definition", cascade="all, delete-orphan")
    parameters          = relationship("KitsaPipelineParameter", back_populates="pipeline_definition", cascade="all, delete-orphan")
    pipeline_runs       = relationship("KitsaOperationsPipelineRun", back_populates="pipeline", cascade="all, delete-orphan")
    recurring_runs      = relationship("KitsaOperationsPipelineRecurringRun", back_populates="pipeline", cascade="all, delete-orphan")


class KitsaOperationsPipelineStageDefinition(Base):
    __tablename__ = 'pipelines_operations_pipeline_stage_definition'
    __table_args__ = (
        UniqueConstraint('pipeline_id', 'stage_id', name='uq_pipelines_operations_pipeline_stage_definition'), 
        {'schema': 'pipelines'}
    )

    id                  = Column(BigInteger , primary_key=True, autoincrement=True)
    pipeline_id         = Column(String     , ForeignKey('pipelines.pipelines_operations_pipeline_definition.pipeline_id', ondelete='CASCADE'), nullable=False)
    stage_id            = Column(String     , nullable=False)  # Unique identifier for this specific stage
    stage_name          = Column(String     , nullable=False)  # Human readable stage name

    display_order       = Column(Integer    , nullable=False, server_default='1')
    stage_description   = Column(String     , nullable=True)

    stage_run_config    = Column(JSONB                  , nullable=False, server_default='{}')  # Stage-specific configuration

    details             = Column(JSONB      , nullable=False, server_default='{}')
    tags                = Column(ARRAY(String), nullable=False, server_default='{}')
    notes               = Column(String     , nullable=True)

    pipeline_definition = relationship("KitsaOperationsPipelineDefinition", back_populates="stage_definitions")
    parameters          = relationship("KitsaStageParameterAssociation", backref="stage", cascade="all, delete-orphan")


class KitsaOperationsPipelineRun(Base):
    __tablename__ = 'pipelines_operations_pipeline_run'
    __table_args__ = (
        {'schema': 'pipelines'}
    )

    id              = Column(BigInteger             , primary_key=True, autoincrement=True)
    pipeline_id     = Column(String                 , ForeignKey('pipelines.pipelines_operations_pipeline_definition.pipeline_id', ondelete='CASCADE'), nullable=False)
    pipeline_name   = Column(String                 , nullable=False)

    # Link to recurring run if this was triggered by a schedule
    recurring_run_id = Column(BigInteger            , ForeignKey('pipelines.pipelines_operations_pipeline_recurring_run.id', ondelete='CASCADE'), nullable=True)

    status          = Column(Enum(PipelineRunStatus, values_callable=lambda x: [e.value for e in x], schema='pipelines'), nullable=False, default=PipelineRunStatus.INITIATED)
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
    pipeline        = relationship("KitsaOperationsPipelineDefinition", back_populates="pipeline_runs")


class KitsaOperationsPipelineRunDetail(Base):
    __tablename__ = 'pipelines_operations_pipeline_run_detail'
    __table_args__ = (
        UniqueConstraint('run_id', 'pipeline_stage_id', name='uq_pipelines_operations_pipeline_run_detail'), 
        {'schema': 'pipelines'}
    )

    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    run_id              = Column(BigInteger             , ForeignKey('pipelines.pipelines_operations_pipeline_run.id', ondelete='CASCADE'), nullable=False)
    pipeline_stage_id   = Column(BigInteger             , ForeignKey('pipelines.pipelines_operations_pipeline_stage_definition.id', ondelete='CASCADE'), nullable=False)
    pipeline_stage_key  = Column(String                 , nullable=False)
    pipeline_stage_name = Column(String                 , nullable=False)  # Human readable stage name

    stage_status        = Column(Enum(PipelineStageStatus, values_callable=lambda x: [e.value for e in x], schema='pipelines'), nullable=False, default=PipelineStageStatus.PENDING)
    stage_order         = Column(Integer                 , nullable=False)  # Execution order within the run

    started_at          = Column(DateTime(timezone=True), nullable=True)
    completed_at        = Column(DateTime(timezone=True), nullable=True)

    stage_run_config    = Column(JSONB                  , nullable=False, server_default='{}')  # Stage-specific configuration

    details             = Column(JSONB                  , nullable=False, server_default='{}')
    run_count           = Column(Integer                , nullable=False, default=0)
    notes               = Column(String                 , nullable=True)

    # Relationships
    pipeline_run        = relationship("KitsaOperationsPipelineRun", back_populates="run_details")


class KitsaOperationsPipelineRecurringRun(Base):
    __tablename__ = 'pipelines_operations_pipeline_recurring_run'
    __table_args__ = (
        {'schema': 'pipelines'}
    )

    id                  = Column(BigInteger             , primary_key=True, autoincrement=True)
    pipeline_id         = Column(String                 , ForeignKey('pipelines.pipelines_operations_pipeline_definition.pipeline_id', ondelete='CASCADE'), nullable=False)
    recurring_run_name  = Column(String                 , nullable=False)

    # Schedule configuration
    schedule_type       = Column(Enum(RecurringScheduleType, values_callable=lambda x: [e.value for e in x], schema='pipelines'), nullable=False)
    schedule_expression = Column(String                 , nullable=False)  # Cron expression, interval string, etc.
    schedule_config     = Column(JSONB                  , nullable=False, server_default='{}')  # Additional schedule details

    # Status and timing
    status              = Column(Enum(RecurringRunStatus, values_callable=lambda x: [e.value for e in x], schema='pipelines'), nullable=False, default=RecurringRunStatus.ACTIVE)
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

    tags                = Column(ARRAY(String)          , nullable=False, server_default='{}')
    notes               = Column(String                 , nullable=True)

    scheduler_arn       = Column(String                 , nullable=True)

    pipeline            = relationship("KitsaOperationsPipelineDefinition", back_populates="recurring_runs")
    triggered_runs      = relationship("KitsaOperationsPipelineRun", back_populates="recurring_run")

    @property
    def scheduler_name(self) -> str:
        return f"{self.pipeline_id}-scheduler-{self.id}"


class KitsaPipelineParameter(Base):
    __tablename__ = 'pipelines_pipeline_parameter'
    __table_args__ = ({'schema': 'pipelines'},)

    id          = Column(BigInteger, primary_key=True, autoincrement=True)
    pipeline_id = Column(String, ForeignKey('pipelines.pipelines_operations_pipeline_definition.pipeline_id', ondelete='CASCADE'), nullable=False)
    name        = Column(String, nullable=False)
    description = Column(String, nullable=True)

    param_type  = Column(Enum(ParameterType, values_callable=lambda x: [e.value for e in x], schema='pipelines'), nullable=False, default=ParameterType.TEXT)
    default     = Column(String, nullable=True)
    choices     = Column(ARRAY(String), nullable=True)

    pipeline_definition = relationship("KitsaOperationsPipelineDefinition", back_populates="parameters")
    associations        = relationship("KitsaStageParameterAssociation", back_populates="parameter")


class KitsaStageParameterAssociation(Base):
    __tablename__ = 'pipelines_stage_parameter_association'
    __table_args__ = (
        UniqueConstraint('stage_id', 'parameter_id', name='uq_stage_parameter'),
        {'schema': 'pipelines'}
    )

    id           = Column(BigInteger, primary_key=True, autoincrement=True)
    stage_id     = Column(BigInteger, ForeignKey('pipelines.pipelines_operations_pipeline_stage_definition.id', ondelete='CASCADE'), nullable=False)
    parameter_id = Column(BigInteger, ForeignKey('pipelines.pipelines_pipeline_parameter.id', ondelete='CASCADE'), nullable=False)

    parameter = relationship("KitsaPipelineParameter", back_populates='associations')
