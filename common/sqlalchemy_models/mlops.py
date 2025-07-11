from sqlalchemy.orm         import DeclarativeBase, relationship
from sqlalchemy             import Column, String, Text, Date, DateTime, Boolean, Integer, Numeric, UniqueConstraint, Index, Float, ARRAY, JSON, DateTime, func, BigInteger
from sqlalchemy.dialects    import postgresql


class Base(DeclarativeBase):
    pass


class FinetuningSourceDatasets(Base):
    __tablename__ = 'kitsa_finetuning_source_datasets'
    __table_args__ = (UniqueConstraint('dataset_name','version_id', name='uq_kitsa_finetuning_source_datasets'), {'schema': 'kitsa_mlops'})

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    dataset_name            = Column(String, nullable=False)
    dataset_version_id      = Column(Integer, nullable=False)
    dataset_description     = Column(String)
    dataset_category        = Column(String, nullable=False)
    num_samples             = Column(Integer)
    hf_dataset_location     = Column(postgresql.JSONB, server_default='{}')

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class FinetuningDataGenerationJob(Base):
    __tablename__ = 'kitsa_finetuning_data_generation_jobs'
    __table_args__ = {'schema': 'kitsa_mlops'}

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)
    dataset_name                    = Column(String, nullable=False)
    dataset_version_id              = Column(Integer, nullable=False)

    llm_model_for_augmentation      = Column(String, nullable=False)

    status                          = Column(String)
    run_data_collection             = Column(Boolean)
    run_curation_augmentation       = Column(Boolean)

    status_data_collection          = Column(postgresql.JSONB, server_default='{}')
    status_curation_augmentation    = Column(postgresql.JSONB, server_default='{}')

    data_stats                      = Column(postgresql.JSONB, server_default='{}')
    token_usage_details             = Column(postgresql.JSONB, server_default='{}')

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}