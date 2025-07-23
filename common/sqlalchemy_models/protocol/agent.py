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
    section_type                = Column(Enum(SectionType, values_callable=lambda x: [e.value for e in x], schema="protocol"), nullable=False)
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



# class AIAgentSession(Base):
#     __tablename__ = "ai_agent_sessions"
#     __table_args__ = {'schema': 'protocol'}
    
#     id = Column(BigInteger, primary_key=True, autoincrement=True)
#     session_id = Column(String(64), nullable=False, unique=True)
#     user_id = Column(BigInteger, nullable=False)
#     protocol_id = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"))
#     section_id = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="SET NULL"))
    
#     # Session details
#     agent_type = Column(String(100), nullable=False)  # research, section_writer, protocol_compiler
#     started_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
#     ended_at = Column(DateTime(timezone=True))
#     is_active = Column(Boolean, default=True)
    
#     # Configuration
#     model_config = Column(JSONB)  # Model parameters, temperature, etc.
#     context_data = Column(JSONB)  # Initial context provided to agent
    
#     # Relationships
#     # protocol = relationship("MyProtocol")
#     # section = relationship("ProtocolSection", back_populates="ai_agent_sessions")
#     # messages = relationship("AIAgentMessage", back_populates="session", cascade="all, delete-orphan")
    
#     # @classmethod
#     # def generate_session_id(cls):
#     #     """Generate a unique session ID"""
#     #     return f"AS-{uuid.uuid4().hex[:16].upper()}"




# class AIAgentMessage(Base):
#     __tablename__ = "ai_agent_messages"
#     __table_args__ = {'schema': 'protocol'}
    
#     id = Column(BigInteger, primary_key=True, autoincrement=True)
#     session_id = Column(BigInteger, ForeignKey('protocol.ai_agent_sessions.id', ondelete="CASCADE"), nullable=False)
#     message_type = Column(String(50), nullable=False)  # user, assistant, system
#     content = Column(Text, nullable=False)
    
#     # Additional data
#     additional_metadata = Column(JSONB)  # Tool calls, sources used, etc.
#     timestamp = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
#     # For tracking edits/regenerations
#     parent_message_id = Column(BigInteger, ForeignKey('protocol.ai_agent_messages.id'))
#     is_current = Column(Boolean, default=True)
    
#     # Relationships
#     session = relationship("AIAgentSession", back_populates="messages")
#     parent_message = relationship("AIAgentMessage", remote_side=[id])