from sqlalchemy             import Column, ForeignKey, String, Index, Boolean, Integer, Numeric, Text, UniqueConstraint, ARRAY, JSON, DateTime, func, Float, BigInteger
from sqlalchemy.dialects    import postgresql
from common.sqlalchemy_models.base_class import Base
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

class IESource(Base):
    __tablename__ = 'kitsa_ie_source'
    __table_args__ = (UniqueConstraint('trial_id', 'version_id', name='uq_smart_match_ie_source'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)
    version_name                = Column(String(255))
    source                      = Column(String(255))
    split_yn                    = Column(Boolean)
    query_mapped_yn             = Column(Boolean)
    query_registered_yn         = Column(Boolean)
    query_dnf_yn                = Column(Boolean)
    criteria_final_yn           = Column(Boolean)
    interim_yn                  = Column(Boolean)
    status                      = Column(postgresql.JSONB, server_default='{}')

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
    tags                        = Column(ARRAY(String), server_default='{}')

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="ie_sources", passive_deletes=True)
    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    



class KitsaIESplit(Base):
    __tablename__ = 'kitsa_ie_split'
    __table_args__ = (UniqueConstraint('trial_id', 'version_id', 'criteria_type', 'criteria_id', name='uq_smart_match_ie_split'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)
    criteria_type               = Column(String(50), nullable=False)
    criteria_id                 = Column(Integer, nullable=False)

    criteria_text               = Column(Text)
    criteria_weight             = Column(Float)
    query_mapping_relation      = Column(String(100))
    query_mapping_description   = Column(Text)
    criteria_info               = Column(postgresql.JSONB, server_default='{}')
    criteria_run_mechanism      = Column(postgresql.JSONB, server_default='{}')

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="ie_splits", passive_deletes=True)
    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class IEQueryMapping(Base):
    __tablename__ = 'kitsa_ie_query_mapping'
    __table_args__ = (UniqueConstraint('criteria_type', 'criteria_id', 'criteria_text', 'query_id', 'query_heading', 'query_text', 'trial_id', 'version_id', name='uq_smart_match_ie_query_mapping'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    criteria_type                   = Column(String(50), nullable=False)
    criteria_id                     = Column(Integer, nullable=False)
    criteria_text                   = Column(Text, nullable=False)
    query_id                        = Column(Integer, nullable=False)
    query_heading                   = Column(String(500), nullable=False)
    query_text                      = Column(Text, nullable=False)
    trial_id                        = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                      = Column(Integer, nullable=False)

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="ie_query_mappings", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    


class QueryRegistry(Base):
    __tablename__ = 'kitsa_ie_query_registry'
    __table_args__ = (UniqueConstraint('query_id', name='uq_smart_match_ie_query_registry'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    query_id                        = Column(Integer, nullable=False)

    query_heading                   = Column(String(500))
    query_text                      = Column(Text)
    query_text_hash                 = Column(String(255))
    query_info                      = Column(postgresql.JSONB, server_default='{}')
    query_run_mechanism             = Column(postgresql.JSONB, server_default='{}')

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class IEInterimGlobalCode(Base):
    __tablename__ = 'kitsa_ie_interim_global_code'
    __table_args__ = (UniqueConstraint('trial_id', 'version_id', name='uq_smart_match_ie_interim_global_code'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)

    query_title                 = Column(String(500))
    query                       = Column(postgresql.JSONB, server_default='{}')
    query_display               = Column(Text)

    notes                       = Column(Text)
    tags                        = Column(ARRAY(String), server_default='{}')
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="ie_interim_global_codes", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class IEInterimLocalCode(Base):
    __tablename__ = 'kitsa_ie_interim_local_code'
    __table_args__ = (UniqueConstraint('org_id', 'trial_id', 'version_id', name='uq_smart_match_ie_interim_local_code'), {'schema': 'smart_match'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(Integer,ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)    
    trial_id                    = Column(BigInteger, ForeignKey('smart_match.my_pre_screening.id', ondelete="CASCADE"), nullable=False)
    version_id                  = Column(Integer, nullable=False)

    query_title                 = Column(String(500))
    query                       = Column(postgresql.JSONB, server_default='{}')
    query_display               = Column(Text)

    notes                       = Column(Text)
    tags                        = Column(ARRAY(String), server_default='{}')
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    # Relationships
    pre_screening = relationship("MyPreScreening", back_populates="ie_interim_local_codes", passive_deletes=True)

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    
class IEQueryRegistryEmbeddings(Base):
    __tablename__ = 'kitsa_ie_query_registry_embeddings'
    __table_args__ = (UniqueConstraint('query_id', 'embedding_model_name', name='uq_kitsa_ie_query_registry_embeddings'), {'schema': 'kitsa'})

    id                              = Column(BigInteger, primary_key=True, autoincrement=True)

    query_id                        = Column(Integer, nullable=False)
    embedding_model_name            = Column(String, nullable=False)

    query_token_length              = Column(Integer)
    query_text_hash                 = Column(String)
    query_embeddings_1024           = Column(Vector(1024))
    embedding_model_length          = Column(Integer)
 