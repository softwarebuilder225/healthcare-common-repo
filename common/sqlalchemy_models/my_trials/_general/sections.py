"""
Pydantic Models for Clinical Trial Protocol Sections
"""

from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, UniqueConstraint, Enum, Table, func, Float
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects    import postgresql
from sqlalchemy.sql import text

from sqlalchemy.orm import relationship, backref


from common.sqlalchemy_models.base_class    import Base
from common.sqlalchemy_models.my_trials._general.enum import SectionType, SectionStatus



class SectionList(Base):
    __tablename__ = "section_list"
    __table_args__ = (
        UniqueConstraint('deliverable_id', 'section_type', 'section_number', name='uq_section_list'),
        {'schema': 'my_trials'}
    )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id  = Column(BigInteger, ForeignKey('my_trials.my_trials_deliverables.id', ondelete="CASCADE"), nullable=False)
    section_type    = Column(Enum(SectionType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False)
    section_number  = Column(String(50), nullable=False)  # e.g., "1.1", "2.3.1"
    title           = Column(String(255), nullable=False)

    status          = Column(Enum(SectionStatus, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, default=SectionStatus.NOT_STARTED)
    tags            = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    notes           = Column(Text)
    
    # Relationships
    deliverable                 = relationship("MyTrialsDeliverables", back_populates="sections", passive_deletes=True)
    agent_settings              = relationship("SectionAgentSettings", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    section_infos               = relationship("SectionInfo", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    content_versions            = relationship("SectionContentVersion", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    workflow_stage_instances    = relationship("WorkflowStageInstance", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    agent_states                = relationship("AgentState", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    event_logs                  = relationship("SectionEventLog", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    conversations               = relationship("Conversation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)
    shared_conversations        = relationship("SharedConversation", back_populates="section", cascade="all, delete-orphan", passive_deletes=True)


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
    deliverable_id              = Column(BigInteger, ForeignKey("my_trials.my_trials_deliverables.id", ondelete="CASCADE"), nullable=False)
    section_id                  = Column(BigInteger, ForeignKey("my_trials.section_list.id", ondelete="CASCADE"), nullable=False)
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
    deliverable                 = relationship("MyTrialsDeliverables", back_populates="section_agent_settings", passive_deletes=True)
    section                     = relationship("SectionList", back_populates="agent_settings", passive_deletes=True)
    model                       = relationship("AgentModelList", foreign_keys=[model_id], passive_deletes=True)
    conversations               = relationship("Conversation", back_populates="agent", cascade="all, delete-orphan", passive_deletes=True)
    shared_conversations        = relationship("SharedConversation", back_populates="agent", cascade="all, delete-orphan", passive_deletes=True)


class SectionInfo(Base):
    __tablename__ = "section_info"
    __table_args__ = {'schema': 'my_trials'}
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id  = Column(BigInteger, ForeignKey("my_trials.my_trials_deliverables.id", ondelete="CASCADE"), nullable=False)
    section_id      = Column(BigInteger, ForeignKey("my_trials.section_list.id", ondelete="CASCADE"), nullable=False)

    info_type               = Column(String(50), nullable=False)  # e.g., "background", "rationale", "documentation"
    info_content            = Column(Text)
    info_metadata           = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    deliverable = relationship("MyTrialsDeliverables", back_populates="section_infos", passive_deletes=True)
    section = relationship("SectionList", back_populates="section_infos", passive_deletes=True)

