from sqlalchemy import Column, String, Boolean, Integer, Float, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects    import postgresql
from sqlalchemy.sql import text

from sqlalchemy.dialects.postgresql import ARRAY
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from uuid import uuid4

from common.sqlalchemy_models.my_trials._agent.enum import ConversationStatus

from common.sqlalchemy_models.base_class import Base


# Conversation Management
class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = {'schema': 'my_trials'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id              = Column(BigInteger, ForeignKey("my_trials.my_trial_deliverables.id", ondelete="CASCADE"), nullable=False)
    section_id                  = Column(BigInteger, ForeignKey("my_trials.my_trial_sections.id", ondelete="CASCADE"), nullable=True)
    agent_settings_id           = Column(BigInteger, ForeignKey("my_trials.section_agent_settings.id", ondelete="CASCADE"), nullable=False)
    user_id                     = Column(BigInteger, ForeignKey("users.users.id", ondelete="CASCADE"), nullable=False)

    title                       = Column(String(255))
    status                      = Column(Enum(ConversationStatus, values_callable=lambda x: [e.value for e in x], schema="my_trials"), default='active')

    max_context_length          = Column(Integer, default=100000)
    temperature                 = Column(Float, default=0)
    message_count               = Column(Integer, default=0)
    total_tokens                = Column(Integer, default=0)
    last_summary_message_id     = Column(BigInteger, ForeignKey("my_trials.conversation_summaries.id", ondelete="SET NULL"), nullable=True)
    
    chat_metadata               = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationships
    deliverable = relationship("MyTrialDeliverable", back_populates="conversations", passive_deletes=True)
    section = relationship("MyTrialSection", back_populates="conversations", passive_deletes=True)
    agent = relationship("SectionAgentSettings", back_populates="conversations", passive_deletes=True)
    messages = relationship("ConversationMessage", back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True)
    agent_states = relationship("AgentState", back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True)
    summaries = relationship("ConversationSummary", back_populates="conversation", foreign_keys="ConversationSummary.conversation_id", cascade="all, delete-orphan", passive_deletes=True)
    last_summary = relationship("ConversationSummary", foreign_keys=[last_summary_message_id], passive_deletes=True)
    user = relationship("User", back_populates="conversations", passive_deletes=True)
    kb_research_agent_results = relationship("KnowledgeBaseResearchAgentResults", back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True)

    @property 
    def agent_master_id(self) -> int:
        """Get the agent_master_id from the agent relationship"""
        return self.agent.agent_master_id if self.agent else None

    @property
    def section_type(self) -> str:
        """Get section_type from the section relationship"""
        return self.section.section_type if self.section else None


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    __table_args__ = {'schema': 'my_trials'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id             = Column(BigInteger, ForeignKey("my_trials.conversations.id", ondelete="CASCADE"), nullable=False)
    role                        = Column(String(20), nullable=False)  # 'user' or 'agent'
    content                     = Column(Text, nullable=False)
    
    token_count                 = Column(Integer)
    model_id                    = Column(BigInteger, ForeignKey("my_trials.agent_model_list.id", ondelete="SET NULL"), nullable=False)
    parent_message_id           = Column(BigInteger, ForeignKey("my_trials.conversation_messages.id", ondelete="SET NULL"), nullable=True)
    is_current                  = Column(Boolean, default=True)

    is_edited                   = Column(Boolean, default=False)
    edit_history                = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    additional_metadata         = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    thinking_steps              = Column(postgresql.JSONB, server_default=text("'[]'::jsonb"))

    # Relationships
    conversation = relationship("Conversation", back_populates="messages", passive_deletes=True)
    model = relationship("AgentModelList", back_populates="conversation_messages", passive_deletes=True)
    parent_message = relationship("ConversationMessage", remote_side=[id], passive_deletes=True)
    child_messages = relationship("ConversationMessage", back_populates="parent_message", foreign_keys=[parent_message_id], cascade="all, delete-orphan", passive_deletes=True)


class ConversationSummary(Base):
    __tablename__ = 'conversation_summaries'
    __table_args__ = {'schema': 'my_trials'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id             = Column(BigInteger, ForeignKey('my_trials.conversations.id', ondelete='CASCADE'), nullable=False)
    summary_type                = Column(String(50), nullable=False) # context_window, session_end, action_items, user_preferences
    content                     = Column(Text, nullable=False)
    key_topics                  = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    important_facts             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    user_preferences            = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    start_message_id            = Column(BigInteger, ForeignKey('my_trials.conversation_messages.id', ondelete="SET NULL"), nullable=False)
    end_message_id              = Column(BigInteger, ForeignKey('my_trials.conversation_messages.id', ondelete="SET NULL"), nullable=False)

    message_count               = Column(Integer, nullable=False)
    token_count                 = Column(Integer, nullable=False)
    version                     = Column(Integer, default=1)

    additional_metadata         = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    conversation = relationship("Conversation", back_populates="summaries", foreign_keys=[conversation_id], passive_deletes=True)
    start_message = relationship("ConversationMessage", foreign_keys=[start_message_id], passive_deletes=True)
    end_message = relationship("ConversationMessage", foreign_keys=[end_message_id], passive_deletes=True)