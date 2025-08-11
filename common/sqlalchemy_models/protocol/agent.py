"""
SQLAlchemy Models for Clinical Trial Protocol System
"""
from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, UUID as SQLAlchemyUUID
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from uuid import uuid4
from datetime import datetime, timezone
import enum
import uuid



from common.sqlalchemy_models.base_class import Base
from common.sqlalchemy_models.protocol.enum import SectionType



class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = {'schema': 'protocol'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id             = Column(BigInteger, ForeignKey("protocol.conversations.id"), nullable=False)
    agent_type                  = Column(String(100), nullable=False)
    user_input                  = Column(Text, nullable=False)
    agent_response              = Column(JSONB, nullable=False)  # Structured response
    tool_calls                  = Column(JSONB)  # Array of tool calls made
    knowledge_items_used        = Column(JSONB)  # Array of knowledge item IDs used
    execution_time_ms           = Column(Integer)
    
    # # Relationships
    # conversation = relationship("Conversation", back_populates="agent_runs")



class AgentState(Base):
    __tablename__ = "agent_states"
    __table_args__ = {'schema': 'protocol'}
    
    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    conversation_id             = Column(BigInteger, ForeignKey("protocol.conversations.id"), nullable=False)
    section_id                  = Column(BigInteger, ForeignKey("protocol.section_list.id"), nullable=False)
    gathered_information        = Column(JSONB)  # Current state of gathered info
    completeness_score          = Column(Integer)  # 0-100
    missing_elements            = Column(JSONB)  # Array of missing elements
    ready_for_finalization      = Column(Boolean, default=False)



class AgentModelList(Base):
    __tablename__ = "agent_model_list"
    __table_args__ = {'schema': 'protocol'}

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    model_name              = Column(String(255), nullable=False)
    model_provider          = Column(String(255), nullable=False)
    model_path              = Column(String(512), nullable=False)
    config                  = Column(JSONB)
