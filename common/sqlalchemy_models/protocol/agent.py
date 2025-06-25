from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from datetime import datetime, timezone
import enum
import uuid

from common.sqlalchemy_models.base_class import Base




class AIAgentSession(Base):
    __tablename__ = "ai_agent_sessions"
    __table_args__ = {'schema': 'protocol'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(String(64), nullable=False, unique=True)
    user_id = Column(BigInteger, ForeignKey('users.users.id'), nullable=False)
    protocol_id = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"))
    section_id = Column(BigInteger, ForeignKey('protocol.protocol_sections.id', ondelete="SET NULL"))
    
    # Session details
    agent_type = Column(String(100), nullable=False)  # research, section_writer, protocol_compiler
    started_at = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    ended_at = Column(DateTime(timezone=True))
    is_active = Column(Boolean, default=True)
    
    # Configuration
    model_config = Column(JSONB)  # Model parameters, temperature, etc.
    context_data = Column(JSONB)  # Initial context provided to agent
    
    # Relationships
    user = relationship("User")
    protocol = relationship("MyProtocol")
    section = relationship("ProtocolSection", back_populates="ai_agent_sessions")
    messages = relationship("AIAgentMessage", back_populates="session", cascade="all, delete-orphan")
    
    @classmethod
    def generate_session_id(cls):
        """Generate a unique session ID"""
        return f"AS-{uuid.uuid4().hex[:16].upper()}"




class AIAgentMessage(Base):
    __tablename__ = "ai_agent_messages"
    __table_args__ = {'schema': 'protocol'}
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, ForeignKey('protocol.ai_agent_sessions.id', ondelete="CASCADE"), nullable=False)
    message_type = Column(String(50), nullable=False)  # user, assistant, system
    content = Column(Text, nullable=False)
    
    # Additional data
    metadata = Column(JSONB)  # Tool calls, sources used, etc.
    timestamp = Column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    
    # For tracking edits/regenerations
    parent_message_id = Column(BigInteger, ForeignKey('protocol.ai_agent_messages.id'))
    is_current = Column(Boolean, default=True)
    
    # Relationships
    session = relationship("AIAgentSession", back_populates="messages")
    parent_message = relationship("AIAgentMessage", remote_side=[id])