"""
SQLAlchemy Models — Agent-Centric Architecture (Orchestrator + Tool Library)
"""
from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, Float
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import relationship
from sqlalchemy.sql import text

from common.sqlalchemy_models.base_class import Base


class AgentModelList(Base):
    """
    Available AI models that agents and tools can use.
    model_id is the stable string reference key used across all init JSON files.
    """
    __tablename__ = "agent_model_list"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    model_id                    = Column(String(100), primary_key=True)  # e.g. 'claude_sonnet_4_6_aws'
    model_name                  = Column(String(255), nullable=False)
    model_provider              = Column(String(255), nullable=False)
    model_path                  = Column(String(512), nullable=False)

    max_tokens                  = Column(Integer)
    max_output_tokens           = Column(Integer)
    supports_tools              = Column(Boolean, default=True)
    supports_streaming          = Column(Boolean, default=True)

    cost_per_input_token        = Column(Float)
    cost_per_output_token       = Column(Float)

    config                      = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    agent_masters_default       = relationship("AgentMaster", back_populates="default_model", foreign_keys="AgentMaster.default_model_id")
    tool_models                 = relationship("AgentMasterTool", back_populates="model", foreign_keys="AgentMasterTool.model_id")
    conversation_messages       = relationship("ConversationMessage", back_populates="model", foreign_keys="ConversationMessage.model_id")


class AgentMaster(Base):
    """
    Master list of true agents: orchestrators and utility agents.

    agent_type is a plain String primary key — add new agents with a single INSERT,
    no schema migration required.

    agent_category values:
      'orchestrator' — user-facing agents (protocol_orchestrator, csr_orchestrator)
      'utility'      — internal pipeline agents (conversation_summary, generate_documents, …)

    System prompt is ALWAYS read live here. It is never copied to any other table.
    """
    __tablename__ = "agent_master"
    __table_args__ = {'schema': 'my_trials'}

    agent_id                    = Column(String(100), primary_key=True)  # e.g. 'protocol_orchestrator'
    agent_name                  = Column(String(255), nullable=False, unique=True)
    agent_description           = Column(Text)
    agent_category              = Column(String(50), nullable=False)     # 'orchestrator' | 'utility'

    default_system_prompt       = Column(Text)
    default_model_id            = Column(String(100), ForeignKey("my_trials.agent_model_list.model_id", ondelete="SET NULL"), nullable=True)
    default_temperature         = Column(Float, default=0.0)
    default_max_tokens          = Column(Integer, default=100000)


    # Relationships
    default_model               = relationship("AgentModelList", back_populates="agent_masters_default", foreign_keys=[default_model_id])
    available_tools             = relationship("AgentAvailableTools", back_populates="agent", cascade="all, delete-orphan", passive_deletes=True)
    conversations               = relationship("Conversation", back_populates="agent_master", passive_deletes=True)
    deliverable_assignments     = relationship("DeliverableAgentAssignment", back_populates="agent_master", passive_deletes=True)


class AgentMasterTool(Base):
    """
    All tools available to agents: specialists (LLM-backed) and function tools (code-backed).

    tool_name is the stable string primary key — add new tools with a single INSERT.

    tool_category values:
      'specialist' — LLM-backed tool, has system_prompt
      'function'   — code-backed tool, system_prompt is null

    tool_scope values:
      'common'         — available to any agent
      'protocol'       — protocol-specific
      'csr'            — CSR-specific
      'site_selection' — site selection-specific

    System prompt is ALWAYS read live here. It is never copied elsewhere.
    """
    __tablename__ = "agent_master_tool"
    __table_args__ = {'schema': 'my_trials'}

    tool_id                     = Column(String(100), primary_key=True)  # e.g. 'objectives_specialist', 'kb_search'
    display_name                = Column(String(255), nullable=False)
    description                 = Column(Text)
    tool_category               = Column(String(50), nullable=False)     # 'specialist' | 'function'
    tool_scope                  = Column(String(50), nullable=False)     # 'common' | 'protocol' | 'csr' | 'site_selection'

    system_prompt               = Column(Text)                           # populated for specialists, null for function tools
    model_id                    = Column(String(100), ForeignKey("my_trials.agent_model_list.model_id", ondelete="SET NULL"), nullable=True)
    temperature                 = Column(Float, default=0.0)

    tool_config                 = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    sequence_order              = Column(Integer, default=0)

    # Relationships
    model                       = relationship("AgentModelList", back_populates="tool_models", foreign_keys=[model_id])
    agent_associations          = relationship("AgentAvailableTools", back_populates="tool", cascade="all, delete-orphan", passive_deletes=True)


class AgentAvailableTools(Base):
    """
    Explicit association: which tools an agent has access to.
    Every row is a deliberate decision — no automatic scope-based injection.
    Composite PK (agent_id, tool_id) — no surrogate id column.
    """
    __tablename__ = "agent_available_tools"
    __table_args__ = {'schema': 'my_trials'}

    agent_id                    = Column(String(100), ForeignKey("my_trials.agent_master.agent_id", ondelete="CASCADE"), primary_key=True)
    tool_id                     = Column(String(100), ForeignKey("my_trials.agent_master_tool.tool_id", ondelete="CASCADE"), primary_key=True)
    sequence_order              = Column(Integer, default=0)

    # Relationships
    agent                       = relationship("AgentMaster", back_populates="available_tools")
    tool                        = relationship("AgentMasterTool", back_populates="agent_associations")


class DeliverableAgentDefault(Base):
    """
    Default orchestrator per deliverable_type.
    Seeded from deliverable_agent_defaults_init.json.
    Used by the deliverable creation handler to auto-assign the correct orchestrator.

    PK = deliverable_type String — no surrogate id.
    """
    __tablename__ = "deliverable_agent_default"
    __table_args__ = {'schema': 'my_trials'}

    deliverable_type            = Column(String(100), primary_key=True)  # e.g. 'protocol', 'csr'
    agent_id                    = Column(String(100), ForeignKey("my_trials.agent_master.agent_id", ondelete="RESTRICT"), nullable=False)

    # Relationships
    agent_master                = relationship("AgentMaster")


class DeliverableAgentAssignment(Base):
    """
    One orchestrator assigned per deliverable instance.
    PK = deliverable_id — one assignment per deliverable, enforced by PK.

    model_override_id and temperature_override are nullable — null means use AgentMaster defaults.
    System prompt is NEVER stored here; always read live from AgentMaster.
    """
    __tablename__ = "deliverable_agent_assignment"
    __table_args__ = {'schema': 'my_trials'}

    deliverable_id              = Column(BigInteger, ForeignKey("my_trials.my_trial_deliverables.id", ondelete="CASCADE"), primary_key=True)
    agent_id                    = Column(String(100), ForeignKey("my_trials.agent_master.agent_id", ondelete="RESTRICT"), nullable=False)
    model_override_id           = Column(String(100), ForeignKey("my_trials.agent_model_list.model_id", ondelete="SET NULL"), nullable=True)
    temperature_override        = Column(Float, nullable=True)

    # Relationships
    deliverable                 = relationship("MyTrialDeliverable", back_populates="agent_assignment", passive_deletes=True)
    agent_master                = relationship("AgentMaster", back_populates="deliverable_assignments")
    model_override              = relationship("AgentModelList", foreign_keys=[model_override_id])

