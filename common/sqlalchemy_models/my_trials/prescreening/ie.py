from sqlalchemy             import Column, ForeignKey, String, Index, Boolean, Integer, Numeric, Text, UniqueConstraint, ARRAY, JSON, DateTime, func, Float, BigInteger
from sqlalchemy.sql         import text
from sqlalchemy.dialects    import postgresql
from common.sqlalchemy_models.base_class import Base
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

class IESource(Base):
    __tablename__ = 'kitsa_ie_source'
    __table_args__ = (UniqueConstraint('trial_id', 'version_id', name='uq_smart_match_ie_source'), {'schema': 'smart_match'})

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)    

    trial_id                    = Column(String(20), nullable=False)
    version_id                  = Column(Integer, nullable=False)
    version_name                = Column(String(255))
    source                      = Column(String(255))
    split_yn                    = Column(Boolean)
    query_mapped_yn             = Column(Boolean)
    query_registered_yn         = Column(Boolean)
    query_dnf_yn                = Column(Boolean)
    criteria_final_yn           = Column(Boolean)
    interim_yn                  = Column(Boolean)
    status                      = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    criteria                    = Column(Text)
    gender                      = Column(String(20))
    minimum_age                 = Column(String(20))
    maximum_age                 = Column(String(20))
    healthy_volunteers          = Column(String(20))
    population                  = Column(Text)
    gender_description          = Column(Text)
    gender_based                = Column(String(20))
    adult                       = Column(String(20))
    child                       = Column(String(20))
    older_adult                 = Column(String(20))

    notes                       = Column(Text)
    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))

    # Relationships
    pre_screenings              = relationship("MyPreScreening", back_populates="ie_source", cascade="all, delete-orphan", passive_deletes=True)
    trial_info                  = relationship("IESourceTrialInfo", back_populates="ie_source", uselist=False, cascade="all, delete-orphan", passive_deletes=True)
    ie_splits                   = relationship("KitsaIESplit", back_populates="ie_source", cascade="all, delete-orphan", passive_deletes=True)
    ie_query_mappings           = relationship("IEQueryMapping", back_populates="ie_source", cascade="all, delete-orphan", passive_deletes=True)
    ie_interim_global_codes     = relationship("IEInterimGlobalCode", back_populates="ie_source", cascade="all, delete-orphan", passive_deletes=True)


class IESourceTrialInfo(Base):
    __tablename__ = "kitsa_ie_source_trial_info"
    __table_args__ = (
        UniqueConstraint('ie_source_id', name='uq_kitsa_ie_source_trial_info'),
        {'schema': 'smart_match'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    ie_source_id            = Column(BigInteger, ForeignKey('smart_match.kitsa_ie_source.id', ondelete="CASCADE"), nullable=False)

    # Trial information
    trial_display_name      = Column(String(20), nullable=False)
    trial_title             = Column(String(512))
    conditions              = Column(ARRAY(String))
    trial_info              = Column(Text)  # Age range, gender, etc.
    sponsors                = Column(ARRAY(String(100)), server_default=text("'{}'::character varying[]"))  # List of sponsors

    # Relationships
    ie_source               = relationship("IESource", back_populates="trial_info", passive_deletes=True)


class KitsaIESplit(Base):
    __tablename__ = 'kitsa_ie_split'
    __table_args__ = (UniqueConstraint('ie_source_id', 'criteria_type', 'criteria_id', name='uq_smart_match_ie_split'), {'schema': 'smart_match'})

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)

    ie_source_id                = Column(BigInteger, ForeignKey('smart_match.kitsa_ie_source.id', ondelete="CASCADE"), nullable=False)
    criteria_type               = Column(String(50), nullable=False)
    criteria_id                 = Column(Integer, nullable=False)

    criteria_text               = Column(Text)
    criteria_weight             = Column(Float)
    query_mapping_relation      = Column(String(100))
    query_mapping_description   = Column(Text)
    criteria_info               = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    criteria_run_mechanism      = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    ie_source                   = relationship("IESource", back_populates="ie_splits", passive_deletes=True)


class IEQueryMapping(Base):
    __tablename__ = 'kitsa_ie_query_mapping'
    __table_args__ = (UniqueConstraint('criteria_type', 'criteria_id', 'criteria_text', 'query_id', 'query_heading', 'query_text', 'ie_source_id', name='uq_smart_match_ie_query_mapping'), {'schema': 'smart_match'})

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)    

    criteria_type                   = Column(String(50), nullable=False)
    criteria_id                     = Column(Integer, nullable=False)
    criteria_text                   = Column(Text, nullable=False)
    query_id                        = Column(Integer, nullable=False)
    query_heading                   = Column(String(500), nullable=False)
    query_text                      = Column(Text, nullable=False)
    ie_source_id                    = Column(BigInteger, ForeignKey('smart_match.kitsa_ie_source.id', ondelete="CASCADE"), nullable=False)

    # Relationships
    ie_source                       = relationship("IESource", back_populates="ie_query_mappings", passive_deletes=True)
    

class QueryRegistry(Base):
    __tablename__ = 'kitsa_ie_query_registry'
    __table_args__ = (UniqueConstraint('query_id', name='uq_smart_match_ie_query_registry'), {'schema': 'smart_match'})

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)

    query_id                        = Column(Integer, nullable=False)

    query_heading                   = Column(String(500))
    query_text                      = Column(Text)
    query_text_hash                 = Column(String(255))
    query_info                      = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    query_run_mechanism             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))


class IEInterimGlobalCode(Base):
    __tablename__ = 'kitsa_ie_interim_global_code'
    __table_args__ = (UniqueConstraint('ie_source_id', name='uq_smart_match_ie_interim_global_code'), {'schema': 'smart_match'})

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)    

    ie_source_id                = Column(BigInteger, ForeignKey('smart_match.kitsa_ie_source.id', ondelete="CASCADE"), nullable=False)

    query_title                 = Column(String(500))
    query                       = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    query_display               = Column(Text)

    notes                       = Column(Text)
    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    additional_info             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    ie_source                   = relationship("IESource", back_populates="ie_interim_global_codes", passive_deletes=True)
    

class IEInterimLocalCode(Base):
    __tablename__ = 'kitsa_ie_interim_local_code'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', name='uq_smart_match_ie_interim_local_code'), {'schema': 'smart_match'})

    id                          = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)

    query_title                 = Column(String(500))
    query                       = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))
    query_display               = Column(Text)

    notes                       = Column(Text)
    tags                        = Column(ARRAY(String), server_default=text("'{}'::character varying[]"))
    additional_info             = Column(postgresql.JSONB, server_default=text("'{}'::jsonb"))

    # Relationships
    pre_screening               = relationship("MyPreScreening", back_populates="ie_interim_local_codes", passive_deletes=True)


class IEQueryRegistryEmbeddings(Base):
    __tablename__ = 'kitsa_ie_query_registry_embeddings'
    __table_args__ = (UniqueConstraint('query_id', 'embedding_model_name', name='uq_kitsa_ie_query_registry_embeddings'), {'schema': 'smart_match'})

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)

    query_id                        = Column(Integer, nullable=False)
    embedding_model_name            = Column(String, nullable=False)

    query_token_length              = Column(Integer)
    query_text_hash                 = Column(String(255))
    query_embeddings_1024           = Column(Vector(1024))
    embedding_model_length          = Column(Integer)
