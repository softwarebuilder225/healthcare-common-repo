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





# Document Generation
class DocumentTemplate(Base):
    __tablename__ = "document_templates"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    template_file_path = Column(String(500))  # Path to Word template
    template_mapping = Column(JSONB)  # Mapping of sections to template placeholders
    created_by = Column(SQLAlchemyUUID(as_uuid=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_active = Column(Boolean, default=True)

class GeneratedDocument(Base):
    __tablename__ = "generated_documents"
    
    id = Column(SQLAlchemyUUID(as_uuid=True), primary_key=True, default=uuid4)
    protocol_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("protocol.my_protocols.id"), nullable=False)
    template_id = Column(SQLAlchemyUUID(as_uuid=True), ForeignKey("document_templates.id"))
    file_path = Column(String(500))
    file_name = Column(String(255))
    generated_by = Column(SQLAlchemyUUID(as_uuid=True), nullable=False)
    generated_at = Column(DateTime(timezone=True), server_default=func.now())
    sections_included = Column(JSONB)  # Which sections were included
    generation_metadata = Column(JSONB)
    
    # Relationships
    protocol = relationship("Protocol", back_populates="documents")
