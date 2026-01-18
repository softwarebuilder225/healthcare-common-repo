from sqlalchemy.orm         import relationship
from sqlalchemy             import Column, String, Text, Date, DateTime, Boolean, Integer, Numeric, UniqueConstraint, Enum, Float, BigInteger, ForeignKey, text
from sqlalchemy.dialects    import postgresql
from common.sqlalchemy_models.mlops.enums   import ModelType


from common.sqlalchemy_models.base_class import Base


class LLMModelDetails(Base):
    __tablename__ = "llm_model_list"
    __table_args__ = (UniqueConstraint('model_name', 'model_type', name='uq_llm_model_list'), {'schema': 'mlops'})

    id                      = Column(Integer, primary_key=True, autoincrement=True)
    model_name              = Column(String(255), nullable=False)
    model_type              = Column(Enum(ModelType, schema='mlops'), nullable=False)  # e.g., 'base', 'finetuned'
    model_location          = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    config                  = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))


class FinetuningResults(Base):
    __tablename__ = "model_finetuning_results"
    __table_args__ = {'schema': 'mlops'}

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    dataset_id                      = Column(BigInteger, ForeignKey("mlops.source_data_list.id", ondelete='CASCADE'), nullable=False)
    base_llm_model_id               = Column(Integer, ForeignKey("mlops.llm_model_list.id", ondelete='CASCADE'), nullable=False)
    finetuned_llm_model_id          = Column(Integer, ForeignKey("mlops.llm_model_list.id", ondelete='CASCADE'), nullable=False)

    hyperparameters                 = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    train_accuracy                  = Column(Float)
    train_f1                        = Column(Float)
    train_precision                 = Column(Float)
    train_recall                    = Column(Float)

    val_accuracy                    = Column(Float)
    val_f1                          = Column(Float)
    val_precision                   = Column(Float)
    val_recall                      = Column(Float)


class BenchmarkingResults(Base):
    __tablename__ = "model_benchmarking_results"
    __table_args__ = {'schema': 'mlops'}

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    dataset_id                      = Column(BigInteger, ForeignKey("mlops.source_data_list.id", ondelete='CASCADE'), nullable=False)
    base_llm_model_id               = Column(Integer, ForeignKey("mlops.llm_model_list.id", ondelete='CASCADE'), nullable=False)
    finetuned_llm_model_id          = Column(Integer, ForeignKey("mlops.llm_model_list.id", ondelete='CASCADE'), nullable=False)

    accuracy                        = Column(Float)
    precision                       = Column(Float)
    recall                          = Column(Float)
    f1_score                        = Column(Float)
    report                          = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    execution_time_seconds          = Column(BigInteger)


class FinetuningJobs(Base):
    __tablename__ = "model_finetuning_jobs"
    __table_args__ = {'schema': 'mlops'}

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    finetuning_results_id           = Column(Integer, ForeignKey("mlops.model_finetuning_results.id", ondelete='CASCADE'))

    status                          = Column(String)
    stage_status                    = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    execution_time_seconds          = Column(BigInteger)
