from sqlalchemy import Column, String, Boolean, Integer, Float, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, UUID as SQLAlchemyUUID
from sqlalchemy.sql import text
from sqlalchemy.orm import relationship, backref
from sqlalchemy.dialects    import postgresql

from sqlalchemy.dialects.postgresql import ARRAY
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from uuid import uuid4

from common.sqlalchemy_models.my_trials._general.enum import ConversationStatus, SectionType

from common.sqlalchemy_models.base_class import Base


# Shared Conversation Management - Can be accessed by any user
class SharedConversation(Base):
    __tablename__ = "shared_conversations"
    __table_args__ = {'schema': 'my_trials'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id              = Column(BigInteger, ForeignKey("my_trials.my_trials_deliverables.id", ondelete="CASCADE"), nullable=False)
    section_id                  = Column(BigInteger, ForeignKey("my_trials.section_list.id", ondelete="CASCADE"), nullable=True)
    agent_settings_id           = Column(BigInteger, ForeignKey("my_trials.section_agent_settings.id", ondelete="CASCADE"), nullable=True)

    title                       = Column(String(255))
    status                      = Column(Enum(ConversationStatus, values_callable=lambda x: [e.value for e in x], schema="my_trials"), default='active')
    is_public                   = Column(Boolean, default=True)  # Shared conversations are public by default
    share_token                 = Column(String(255), unique=True, nullable=True)  # Optional token for sharing via link

    max_context_length          = Column(Integer, default=100000)
    temperature                 = Column(Float, default=0)
    message_count               = Column(Integer, default=0)
    total_tokens                = Column(Integer, default=0)
    last_summary_message_id     = Column(BigInteger, ForeignKey("my_trials.shared_conversation_summaries.id", ondelete="SET NULL"), nullable=True)
    
    chat_metadata               = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    
    # Relationships
    deliverable = relationship("MyTrialsDeliverables", back_populates="shared_conversations", passive_deletes=True)
    section = relationship("SectionList", back_populates="shared_conversations", passive_deletes=True)
    agent = relationship("SectionAgentSettings", back_populates="shared_conversations", passive_deletes=True)
    messages = relationship("SharedConversationMessage", back_populates="conversation", cascade="all, delete-orphan", passive_deletes=True)
    summaries = relationship("SharedConversationSummary", back_populates="conversation", foreign_keys="SharedConversationSummary.conversation_id", cascade="all, delete-orphan", passive_deletes=True)
    last_summary = relationship("SharedConversationSummary", foreign_keys=[last_summary_message_id], passive_deletes=True)

    @property 
    def agent_master_id(self) -> int:
        """Get the agent_master_id from the agent relationship"""
        return self.agent.agent_master_id if self.agent else None

    @property
    def section_type(self) -> str:
        """Get section_type from the section relationship"""
        return self.section.section_type if self.section else None


class SharedConversationMessage(Base):
    __tablename__ = "shared_conversation_messages"
    __table_args__ = {'schema': 'my_trials'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id             = Column(BigInteger, ForeignKey("my_trials.shared_conversations.id", ondelete="CASCADE"), nullable=False)
    role                        = Column(String(20), nullable=False)  # 'user' or 'agent'
    content                     = Column(Text, nullable=False)
    
    token_count                 = Column(Integer)
    model_id                    = Column(BigInteger, ForeignKey("my_trials.agent_model_list.id", ondelete="SET NULL"), nullable=False)
    parent_message_id           = Column(BigInteger, ForeignKey("my_trials.shared_conversation_messages.id", ondelete="SET NULL"), nullable=True)
    is_current                  = Column(Boolean, default=True)

    is_edited                   = Column(Boolean, default=False)
    edit_history                = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    additional_metadata         = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    conversation = relationship("SharedConversation", back_populates="messages", passive_deletes=True)
    model = relationship("AgentModelList", back_populates="shared_conversation_messages", passive_deletes=True)
    parent_message = relationship("SharedConversationMessage", remote_side=[id], passive_deletes=True)
    child_messages = relationship("SharedConversationMessage", back_populates="parent_message", foreign_keys=[parent_message_id], cascade="all, delete-orphan", passive_deletes=True)


class SharedConversationSummary(Base):
    __tablename__ = 'shared_conversation_summaries'
    __table_args__ = {'schema': 'my_trials'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id             = Column(BigInteger, ForeignKey('my_trials.shared_conversations.id', ondelete='CASCADE'), nullable=False)
    summary_type                = Column(String(50), nullable=False) # context_window, session_end, action_items, user_preferences
    content                     = Column(Text, nullable=False)
    key_topics                  = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    important_facts             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    user_preferences            = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    start_message_id            = Column(BigInteger, ForeignKey('my_trials.shared_conversation_messages.id', ondelete="SET NULL"), nullable=False)
    end_message_id              = Column(BigInteger, ForeignKey('my_trials.shared_conversation_messages.id', ondelete="SET NULL"), nullable=False)

    message_count               = Column(Integer, nullable=False)
    token_count                 = Column(Integer, nullable=False)
    version                     = Column(Integer, default=1)

    additional_metadata         = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    conversation = relationship("SharedConversation", back_populates="summaries", foreign_keys=[conversation_id], passive_deletes=True)
    start_message = relationship("SharedConversationMessage", foreign_keys=[start_message_id], passive_deletes=True)
    end_message = relationship("SharedConversationMessage", foreign_keys=[end_message_id], passive_deletes=True)