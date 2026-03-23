from sqlalchemy                     import Column, String, Boolean, Integer, BigInteger, ForeignKey, Text, DateTime, UniqueConstraint, Enum, Table, func
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.sql                 import text

from common.sqlalchemy_models.base_class    import Base
from .enum                                  import ModuleType, DeliverableType, SectionType, WorkflowStageType, WorkflowType


class RefModules(Base):
    """Reference table for module definitions"""
    __tablename__ = "ref_modules"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    module_uq_id    = Column(Enum(ModuleType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), primary_key=True, nullable=False)
    sequence_order  = Column(Integer, nullable=True)
    name            = Column(String(255), nullable=False)
    description     = Column(Text)


class RefDeliverables(Base):
    """Reference table for deliverable definitions"""
    __tablename__ = "ref_deliverables"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    deliverable_uq_id   = Column(Enum(DeliverableType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), primary_key=True, nullable=False)
    module_uq_id        = Column(Enum(ModuleType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), ForeignKey('my_trials.ref_modules.module_uq_id', ondelete='CASCADE'), nullable=False)
    sequence_order      = Column(Integer, nullable=True)
    name                = Column(String(255), nullable=False)
    description         = Column(Text)
    stage               = Column(String(100))
    category            = Column(String(100))


class RefSections(Base):
    """Reference table for section definitions"""
    __tablename__ = "ref_sections"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    section_uq_id               = Column(String(100), primary_key=True, nullable=False)
    module_uq_id                = Column(Enum(ModuleType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), ForeignKey('my_trials.ref_modules.module_uq_id', ondelete='CASCADE'), nullable=False)
    deliverable_uq_id           = Column(String(100), nullable=True)  # "__all__" for virtual sections, specific deliverable_uq_id for static sections
    applicable_deliverables     = Column(ARRAY(String), nullable=True)  # NULL = all deliverables; list = only those deliverables
    agent_id                    = Column(String(100), nullable=True)   # agent responsible for this section
    section_type                = Column(Enum(SectionType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False)
    sequence_order              = Column(Integer, nullable=True)
    section_number              = Column(String(50))
    title                       = Column(String(500), nullable=False)
    description                 = Column(Text)
    is_virtual                  = Column(Boolean, default=False, nullable=False)
    auto_initialize             = Column(Boolean, default=False, nullable=False)


class RefStages(Base):
    """Reference table for workflow stage definitions"""
    __tablename__ = "ref_stages"
    __table_args__ = (
        {'schema': 'my_trials'}
    )

    workflow_id         = Column(Integer, primary_key=True, nullable=False)
    stage_type          = Column(Enum(WorkflowStageType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), primary_key=True, nullable=False)
    workflow_type       = Column(Enum(WorkflowType, values_callable=lambda x: [e.value for e in x], schema='my_trials'), nullable=False, server_default='approval')
    sequence_order      = Column(Integer, nullable=True)
    stage_name          = Column(String(255), nullable=False)
    description         = Column(Text)
    is_editable         = Column(Boolean, default=False, nullable=False)
    needs_feedback      = Column(Boolean, default=False, nullable=False)
    needs_comment       = Column(Boolean, default=False, nullable=False)
    needs_content       = Column(Boolean, default=False, nullable=False)
    is_skippable        = Column(Boolean, default=False, nullable=False)
    min_approvers       = Column(Integer, default=1, nullable=False)
    max_approvers       = Column(Integer, default=1, nullable=False)
    workflow_actions    = Column(JSONB, server_default=text("'{}'::jsonb"))
