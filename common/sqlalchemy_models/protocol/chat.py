from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, UUID as SQLAlchemyUUID
from sqlalchemy.orm import relationship, backref

from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from uuid import uuid4

from .enum import ConversationStatus, SectionType

from common.sqlalchemy_models.base_class import Base


# Conversation Management
class Conversation(Base):
    __tablename__ = "conversations"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    protocol_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("protocols.id"), nullable=False)
    section_type = Column(Enum(SectionType), nullable=False)
    title = Column(String(255))
    status = Column(Enum(ConversationStatus), default=ConversationStatus.ACTIVE)
    chat_metadata = Column(JSONB)
    
    # Relationships
    protocol = relationship("Protocol", back_populates="conversations")
    messages = relationship("ConversationMessage", back_populates="conversation")
    agent_runs = relationship("AgentRun", back_populates="conversation")

class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    conversation_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("conversations.id"), nullable=False)
    role = Column(String(20), nullable=False)  # 'user' or 'agent'
    content = Column(Text, nullable=False)
    chat_metadata = Column(JSONB)
    
    # Relationships
    conversation = relationship("Conversation", back_populates="messages")