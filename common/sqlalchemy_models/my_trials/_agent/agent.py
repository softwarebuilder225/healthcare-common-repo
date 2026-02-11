"""
SQLAlchemy Models for Clinical Trial Protocol System - Agent-Centric Architecture
"""
from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, Float
from sqlalchemy.dialects    import postgresql
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func, text
import enum

from common.sqlalchemy_models.base_class        import Base
from common.sqlalchemy_models.my_trials._agent.enum     import AgentType


class AgentMaster(Base):
    """
    Master list of available agents in the system.
    Each agent type can handle specific protocol development tasks.
    """
    __tablename__ = "agent_master"
    __table_args__ = (
        UniqueConstraint('agent_name', name='uq_agent_master'),
        {'schema': 'my_trials'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    agent_type                  = Column(Enum(AgentType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, unique=True)
    agent_name                  = Column(String(255), nullable=False)
    agent_description           = Column(Text)
    
    # Agent capabilities and configuration
    default_system_prompt       = Column(Text)
    default_model_id            = Column(BigInteger, ForeignKey("my_trials.agent_model_list.id", ondelete="SET NULL"), nullable=True)
    default_temperature         = Column(Float, default=0)
    default_max_tokens          = Column(Integer, default=100000)
    
    # Agent metadata
    is_active                   = Column(Boolean, default=True)    
    agent_config                = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationships
    agent_section_settings      = relationship("SectionAgentSettings", back_populates="agent_master", cascade="all, delete-orphan", passive_deletes=True)
    default_model               = relationship("AgentModelList", foreign_keys=[default_model_id], passive_deletes=True)


class AgentState(Base):
    """
    Maintains the current state of agent work across conversations.
    This allows agents to maintain context and progress tracking.
    """
    __tablename__ = "agent_states"
    __table_args__ = (
        UniqueConstraint('section_id', 'conversation_id', name='uq_agent_state'),
        {'schema': 'my_trials'}
    )
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    section_id                  = Column(BigInteger, ForeignKey("my_trials.my_trial_sections.id", ondelete="CASCADE"), nullable=True)
    conversation_id             = Column(BigInteger, ForeignKey("my_trials.conversations.id", ondelete="CASCADE"), nullable=True)
    
    # State tracking
    gathered_information        = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    completeness_score          = Column(Integer)  # 0-100
    missing_elements            = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    conversation_summary        = Column(Text)
    ready_for_finalization      = Column(Boolean, default=False)
    
    # Progress tracking

    # Relationships
    section                     = relationship("MyTrialSection", back_populates="agent_states", passive_deletes=True)
    conversation                = relationship("Conversation", back_populates="agent_states", passive_deletes=True)


class AgentModelList(Base):
    """
    Available AI models that agents can use.
    """
    __tablename__ = "agent_model_list"
    __table_args__ = (
        UniqueConstraint('model_name', 'model_provider', name='uq_agent_model_name_provider'),
        {'schema': 'my_trials'}
    )


    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    model_name                  = Column(String(255), nullable=False)
    model_provider              = Column(String(255), nullable=False)
    model_path                  = Column(String(512), nullable=False)
    
    # Model capabilities
    max_tokens                  = Column(Integer)
    max_output_tokens           = Column(Integer)
    supports_tools              = Column(Boolean, default=True)
    supports_streaming          = Column(Boolean, default=True)
    
    # Pricing and performance
    cost_per_input_token        = Column(Float)
    cost_per_output_token       = Column(Float)
    
    # Model metadata
    is_active                   = Column(Boolean, default=True)    
    config                      = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationships
    agent_masters_default       = relationship("AgentMaster", back_populates="default_model", foreign_keys="AgentMaster.default_model_id")
    section_agent_settings      = relationship("SectionAgentSettings", back_populates="model", foreign_keys="SectionAgentSettings.model_id")
    conversation_messages       = relationship("ConversationMessage", back_populates="model", foreign_keys="ConversationMessage.model_id")
    shared_conversation_messages = relationship("SharedConversationMessage", back_populates="model", foreign_keys="SharedConversationMessage.model_id")


class SectionAgentSettings(Base):
    """
    Agent configuration for a protocol section.
    
    Settings are copied from AgentMaster template on section initialization,
    then can be customized per section. Self-contained for runtime performance
    (no JOINs needed to execute agent).
    
    Each section has exactly ONE agent assigned (enforced by unique constraint).
    Multi-agent collaboration happens via tool calling, not multiple DB records.
    """
    __tablename__ = "section_agent_settings"
    __table_args__ = (
        UniqueConstraint('deliverable_id', 'section_id', name='uq_section_agent_settings'),
        {'schema': 'my_trials'}
    )

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id              = Column(BigInteger, ForeignKey("my_trials.my_trial_deliverables.id", ondelete="CASCADE"), nullable=False)
    section_id                  = Column(BigInteger, ForeignKey("my_trials.my_trial_sections.id", ondelete="CASCADE"), nullable=True)
    agent_master_id             = Column(BigInteger, ForeignKey("my_trials.agent_master.id", ondelete="CASCADE"), nullable=False)
    
    instance_description        = Column(Text)
    
    # Agent execution settings (copied from AgentMaster, can be customized)
    system_prompt               = Column(Text)  # Agent's instructions
    model_id                    = Column(BigInteger, ForeignKey("my_trials.agent_model_list.id", ondelete="SET NULL"), nullable=True)
    max_tokens                  = Column(Integer)  # Input context window limit
    max_output_tokens           = Column(Integer)  # Generation output limit
    temperature                 = Column(Float)    # Sampling temperature (0.0-2.0)
    
    # Instance state
    instance_config             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))  # Instance-specific configuration
    
    # Relationships
    agent_master                = relationship("AgentMaster", back_populates="agent_section_settings", passive_deletes=True)
    deliverable                 = relationship("MyTrialDeliverable", back_populates="section_agent_settings", passive_deletes=True)
    section                     = relationship("MyTrialSection", back_populates="agent_settings", passive_deletes=True)
    model                       = relationship("AgentModelList", foreign_keys=[model_id], passive_deletes=True)
    conversations               = relationship("Conversation", back_populates="agent", cascade="all, delete-orphan", passive_deletes=True)
    shared_conversations        = relationship("SharedConversation", back_populates="agent", cascade="all, delete-orphan", passive_deletes=True)

