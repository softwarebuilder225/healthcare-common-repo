"""
Pydantic Models for Clinical Trial Protocol Sections
"""

from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, UUID as SQLAlchemyUUID, func
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.orm import relationship, backref

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any, Union
from datetime import datetime, date
import uuid
from uuid import uuid4

from common.sqlalchemy_models.base_class import Base

from common.sqlalchemy_models.protocol.enum import ConversationStatus, SectionType, SectionStatus




# Protocol Section Management
class ProtocolSection(Base):
    __tablename__ = "protocol_sections"
    __table_args__ = {'schema': 'protocol'}
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    protocol_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("protocol.my_protocols.id"), nullable=False)
    conversation_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("protocol.conversations.id"))
    section_type = Column(Enum(SectionType), nullable=False)
    content = Column(JSONB, nullable=False)  # Structured section content
    version = Column(Integer, default=1)
    is_current = Column(Boolean, default=True)
    status = Column(Enum(ConversationStatus), default=ConversationStatus.PENDING_APPROVAL)
    created_by = Column(SQLAlchemyUUID(as_uuid=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    approved_by = Column(SQLAlchemyUUID(as_uuid=True))
    approved_at = Column(DateTime(timezone=True))
    reviewer_notes = Column(Text)
    
    # Relationships
    # protocol = relationship("MyProtocol", back_populates="sections")
    # approvals = relationship("SectionApproval", back_populates="section")

class ProtocolSectionList(Base):
    __tablename__ = "sections_list"
    __table_args__ = (
        UniqueConstraint('protocol_id', 'section_type', 'section_number', name='uq_protocol_section'),
        {'schema': 'protocol'}
    )
    
    id              = Column(BigInteger, primary_key=True, autoincrement=True)
    protocol_id     = Column(BigInteger, ForeignKey('protocol.my_protocols.id', ondelete="CASCADE"), nullable=False)
    section_type    = Column(Enum(SectionType, schema='protocol'), nullable=False)
    section_number  = Column(String(50), nullable=False)  # e.g., "1.1", "2.3.1"
    title           = Column(String(255), nullable=False)
    status          = Column(Enum(SectionStatus, schema='protocol'), nullable=False, default=SectionStatus.NOT_STARTED)
    
    # Current version tracking
    current_version_id = Column(BigInteger, ForeignKey('protocol.section_content_versions.id'))
    latest_approved_version_id = Column(BigInteger, ForeignKey('protocol.section_content_versions.id'))
    
    # Configuration for AI agents
    background_info = Column(Text)  # Additional context for AI agents
    prompt_template = Column(Text)  # Kitsa-provided prompt template
    
    # Lock mechanism
    is_locked = Column(Boolean, default=False)
    locked_by = Column(BigInteger)
    locked_at = Column(DateTime(timezone=True))
    
    # Relationships
    # protocol                = relationship("MyProtocol", back_populates="sections")
    # content_versions        = relationship("SectionContentVersion", back_populates="section", cascade="all, delete-orphan", foreign_keys="SectionContentVersion.section_id")
    # current_version         = relationship("SectionContentVersion", foreign_keys=[current_version_id], post_update=True)
    # latest_approved_version = relationship("SectionContentVersion", foreign_keys=[latest_approved_version_id], post_update=True)
    # approval_history        = relationship("SectionApprovalHistory", back_populates="section", cascade="all, delete-orphan")
    # ai_agent_sessions       = relationship("AIAgentSession", back_populates="section", cascade="all, delete-orphan")
    # comments                = relationship("SectionComment", back_populates="section", cascade="all, delete-orphan")
    # workflow_history        = relationship("SectionWorkflowHistory", back_populates="section", cascade="all, delete-orphan")