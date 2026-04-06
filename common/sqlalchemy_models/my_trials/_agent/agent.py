"""
SQLAlchemy Models — Agent-Centric Architecture (Orchestrator + Tool Library)

Core tables:
  - AgentModelList: available AI models
  - AgentMaster: master agent registry (orchestrators, utility agents)
  - AgentMasterTool: tool registry (specialists, function tools)
  - AgentAvailableTools: universal association (agent→tool AND agent→agent)
  - AgentScratchpad: shared working memory scoped to conversation or job
"""
from sqlalchemy import (
    Column, String, Boolean, Integer, BigInteger, ForeignKey,
    Text, Float, CheckConstraint, UniqueConstraint,
)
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
    __table_args__ = {'schema': 'my_trials'}

    model_id                    = Column(String(100), primary_key=True)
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
    Master list of agents: orchestrators and utility agents.

    agent_id is a plain String primary key — add new agents with a single INSERT,
    no schema migration required.

    agent_category values:
      'orchestrator' — user-facing agents (protocol_orchestrator, csr_orchestrator)
      'utility'      — internal pipeline agents (conversation_summary, generate_documents, …)

    System prompt is ALWAYS read live here. It is never copied to any other table.
    """
    __tablename__ = "agent_master"
    __table_args__ = {'schema': 'my_trials'}

    agent_id                    = Column(String(100), primary_key=True)
    agent_name                  = Column(String(255), nullable=False, unique=True)
    agent_description           = Column(Text)
    agent_category              = Column(String(50), nullable=False)

    default_system_prompt       = Column(Text)
    default_model_id            = Column(String(100), ForeignKey("my_trials.agent_model_list.model_id", ondelete="SET NULL"), nullable=True)
    default_temperature         = Column(Float, default=0.0)
    default_max_tokens          = Column(Integer, default=100000)

    # Relationships
    default_model               = relationship("AgentModelList", back_populates="agent_masters_default", foreign_keys=[default_model_id])
    available_capabilities      = relationship("AgentAvailableTools", back_populates="agent", cascade="all, delete-orphan", passive_deletes=True,
                                               foreign_keys="AgentAvailableTools.agent_id")
    conversations               = relationship("Conversation", back_populates="agent_master", passive_deletes=True)


class AgentMasterTool(Base):
    """
    All tools available to agents: specialists (LLM-backed) and function tools (code-backed).

    tool_id is the stable string primary key — add new tools with a single INSERT.

    tool_category values:
      'specialist' — LLM-backed sub-agent, has system_prompt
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

    tool_id                     = Column(String(100), primary_key=True)
    display_name                = Column(String(255), nullable=False)
    description                 = Column(Text)
    tool_category               = Column(String(50), nullable=False)
    tool_scope                  = Column(String(50), nullable=False)

    system_prompt               = Column(Text)
    model_id                    = Column(String(100), ForeignKey("my_trials.agent_model_list.model_id", ondelete="SET NULL"), nullable=True)
    temperature                 = Column(Float, default=0.0)

    tool_config                 = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    sequence_order              = Column(Integer, default=0)

    # Relationships
    model                       = relationship("AgentModelList", back_populates="tool_models", foreign_keys=[model_id])
    agent_associations          = relationship("AgentAvailableTools", back_populates="tool", cascade="all, delete-orphan", passive_deletes=True,
                                               foreign_keys="AgentAvailableTools.tool_id")


class AgentAvailableTools(Base):
    """
    Universal capability association: maps an agent to its available tools AND sub-agents.

    target_type discriminates the association kind:
      'tool'  → tool_id points to AgentMasterTool (specialist or function tool)
      'agent' → target_agent_id points to another AgentMaster (sub-agent delegation)

    Every row is a deliberate decision — no automatic scope-based injection.
    """
    __tablename__ = "agent_available_tools"
    __table_args__ = (
        CheckConstraint(
            "(target_type = 'tool' AND tool_id IS NOT NULL AND target_agent_id IS NULL) OR "
            "(target_type = 'agent' AND target_agent_id IS NOT NULL AND tool_id IS NULL)",
            name='chk_agent_available_tools_target_type',
        ),
        UniqueConstraint('agent_id', 'tool_id', name='uix_agent_tool'),
        UniqueConstraint('agent_id', 'target_agent_id', name='uix_agent_agent'),
        {'schema': 'my_trials'},
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    agent_id                    = Column(String(100), ForeignKey("my_trials.agent_master.agent_id", ondelete="CASCADE"), nullable=False)
    target_type                 = Column(String(20), nullable=False, server_default=text("'tool'::character varying"))
    tool_id                     = Column(String(100), ForeignKey("my_trials.agent_master_tool.tool_id", ondelete="CASCADE"), nullable=True)
    target_agent_id             = Column(String(100), ForeignKey("my_trials.agent_master.agent_id", ondelete="CASCADE"), nullable=True)
    sequence_order              = Column(Integer, nullable=False, server_default=text("0"))
    delegation_config           = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    agent                       = relationship("AgentMaster", back_populates="available_capabilities", foreign_keys=[agent_id])
    tool                        = relationship("AgentMasterTool", back_populates="agent_associations", foreign_keys=[tool_id])
    target_agent                = relationship("AgentMaster", foreign_keys=[target_agent_id])


class AgentScratchpad(Base):
    """
    Shared working memory for agents within a conversation or job.

    Write-through: Redis (fast reads, 4h TTL) + DB (durability).
    Scoped by (scope_type, scope_id) — one scratchpad per conversation or job.

    Predefined key conventions:
      design_decisions    — trial design choices made during conversation
      user_preferences    — stated user constraints/preferences
      gathered_evidence   — KB search results worth remembering
      open_questions      — unresolved items
      current_plan        — active plan for complex queries
      section_dependencies — cross-section references
    """
    __tablename__ = "agent_scratchpad"
    __table_args__ = (
        UniqueConstraint('scope_type', 'scope_id', 'key', name='uq_scratchpad_entry'),
        {'schema': 'my_trials'},
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    scope_type                  = Column(String(20), nullable=False)
    scope_id                    = Column(BigInteger, nullable=False)
    key                         = Column(String(255), nullable=False)
    value                       = Column(postgresql.JSONB, nullable=False)
    written_by                  = Column(String(100), nullable=False)
    version                     = Column(Integer, nullable=False, server_default=text("1"))
