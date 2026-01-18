from sqlalchemy import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table
from sqlalchemy.dialects    import postgresql
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func, text
from datetime import datetime, timezone
import enum

from common.sqlalchemy_models.base_class import Base


# Document Generation
class DocumentTemplate(Base):
    __tablename__ = "document_templates"
    __table_args__ = {'schema': 'my_trials'}
    
    id                           = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id               = Column(BigInteger, ForeignKey("my_trials.my_trials_deliverables.id", ondelete="CASCADE"), nullable=True)
    name                         = Column(String(255), nullable=False)
    description                  = Column(Text)
    template_file_path           = Column(String(500))  # Path to Word template
    template_mapping             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    is_active                    = Column(Boolean, default=True)
    
    # Relationships
    deliverable                  = relationship("MyTrialsDeliverables", back_populates="document_templates", passive_deletes=True)
    generated_documents          = relationship("GeneratedDocument", back_populates="template", cascade="all, delete-orphan", passive_deletes=True)


class GeneratedDocument(Base):
    __tablename__ = "generated_documents"
    __table_args__ = {'schema': 'my_trials'}

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)
    deliverable_id              = Column(BigInteger, ForeignKey("my_trials.my_trials_deliverables.id", ondelete="CASCADE"), nullable=False)
    template_id                 = Column(BigInteger, ForeignKey("my_trials.document_templates.id", ondelete="SET NULL"))
    file_path                   = Column(String(500))
    file_name                   = Column(String(255))
    sections_included           = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    generation_metadata         = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    deliverable = relationship("MyTrialsDeliverables", back_populates="generated_documents", passive_deletes=True)
    template = relationship("DocumentTemplate", back_populates="generated_documents", passive_deletes=True)
