from sqlalchemy.orm                         import DeclarativeBase, relationship
from sqlalchemy                             import Column, String, Text, Date, DateTime, Boolean, Integer, Numeric, UniqueConstraint, BigInteger, ForeignKey, Enum, text
from sqlalchemy.dialects                    import postgresql
from common.sqlalchemy_models.mlops.enums   import PurposeType


from common.sqlalchemy_models.base_class import Base


class SourceDataList(Base):
    __tablename__ = 'source_data_list'
    __table_args__ = (UniqueConstraint('name','version_id', name='uq_source_dataset_list'), {'schema': 'mlops'})

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    name                    = Column(String, nullable=False)
    version_id              = Column(Integer, nullable=False)
    description             = Column(Text)
    category                = Column(String(100), nullable=False)       # e.g., "doctor_patient_conversation", "icd10", "mimic", "medical_calculator"
    purpose                 = Column(Enum(PurposeType, schema='mlops'), nullable=False)     # e.g., "finetuning", "benchmarking"
    num_samples             = Column(Integer)
    dataset_location        = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    
    # jobs                    = relationship("SourceDataGenerationJobs", back_populates="data_list", cascade="all, delete-orphan", passive_deletes=True)

class SourceDataGenerationJobs(Base):
    __tablename__ = 'source_data_generation_jobs'
    __table_args__ = {'schema': 'mlops'}

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)
    dataset_id                      = Column(BigInteger, ForeignKey('mlops.source_data_list.id', ondelete='CASCADE'), nullable=False)
    llm_model                       = Column(String, nullable=False)

    status                          = Column(String)
    stage_status                    = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    data_stats                      = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    token_usage_details             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationship - Add passive_deletes=True
    # data_list                       = relationship("SourceDataList", back_populates="jobs", passive_deletes=True)