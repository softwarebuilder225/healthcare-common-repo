from sqlalchemy import Column, String, Boolean, Integer, Float, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship, backref

from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from uuid import uuid4

from common.sqlalchemy_models.protocol.enum import ConversationStatus, SectionType

from common.sqlalchemy_models.base_class import Base


# Conversation Management
class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = {'schema': 'protocol'}

    id                          = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    protocol_id                 = Column(String(16), ForeignKey("protocol.my_protocols.id"), nullable=False)
    section_type                = Column(Enum(SectionType, values_callable=lambda x: [e.value for e in x], schema="protocol"), nullable=False)
    title                       = Column(String(255))
    status                      = Column(Enum(ConversationStatus, values_callable=lambda x: [e.value for e in x], schema="protocol"), default='active')

    max_context_length          = Column(Integer, default=100000)
    temperature                 = Column(Float, default=0)
    message_count               = Column(Integer, default=0)
    total_tokens                = Column(Integer, default=0)
    last_summary_message_id     = Column(SQLAlchemyUUID(as_uuid=True))
    summary_version             = Column(Integer, default=0)
    
    chat_metadata               = Column(JSONB)
    
    # # Relationships
    # protocol = relationship("Protocol", back_populates="conversations")
    # messages = relationship("ConversationMessage", back_populates="conversation")
    # agent_runs = relationship("AgentRun", back_populates="conversation")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    __table_args__ = {'schema': 'protocol'}

    id                          = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    conversation_id             = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("protocol.conversations.id"), nullable=False)
    role                        = Column(String(20), nullable=False)  # 'user' or 'agent'
    content                     = Column(Text, nullable=False)
    
    token_count                 = Column(Integer)
    model_id                    = Column(SQLAlchemyUUID(as_uuid=True))  # foreign key to the list of models available - litellm config details (name, etc)
    parent_message_id           = Column(SQLAlchemyUUID(as_uuid=True))
    is_current                  = Column(Boolean, default=True)

    is_edited                   = Column(Boolean, default=False)
    edit_history                = Column(JSONB, default=list)

    additional_metadata         = Column(JSONB)

    # # Relationships
    # conversation = relationship("Conversation", back_populates="conversation_messages")



class ConversationSummary(Base):
    __tablename__ = 'conversation_summaries'
    __table_args__ = {'schema': 'protocol'}

    id                          = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    conversation_id             = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey('protocol.conversations.id', ondelete='CASCADE'), nullable=False)
    summary_type                = Column(String(50), nullable=False) # context_window, session_end, action_items, user_preferences -  can be removed
    content                     = Column(Text, nullable=False)
    key_topics                  = Column(JSONB, default=list)
    important_facts             = Column(JSONB, default=list)
    user_preferences            = Column(JSONB, default=dict)

    start_message_id            = Column(SQLAlchemyUUID(as_uuid=True), nullable=False)
    end_message_id              = Column(SQLAlchemyUUID(as_uuid=True), nullable=False)
    message_count               = Column(Integer, nullable=False)
    token_count                 = Column(Integer, nullable=False)
    version                     = Column(Integer, default=1)

    additional_metadata         = Column(JSONB)


    # # Relationships
    # conversation = relationship("Conversation", back_populates="conversation_summaries")