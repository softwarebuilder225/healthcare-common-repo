from sqlalchemy             import Column, String, Index, Boolean, Integer, Numeric, UniqueConstraint, ARRAY, JSON, DateTime, func, Float, BigInteger
from sqlalchemy.dialects    import postgresql

from .base import Base



class IESource(Base):
    __tablename__ = 'kitsa_ie_source'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', name='uq_kitsa_ie_source'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    version_name                = Column(String)
    source                      = Column(String)
    split_yn                    = Column(Boolean)
    query_mapped_yn             = Column(Boolean)
    query_registered_yn         = Column(Boolean)
    query_dnf_yn                = Column(Boolean)
    criteria_final_yn           = Column(Boolean)
    interim_yn                  = Column(Boolean)
    status                      = Column(postgresql.JSONB, server_default='{}')

    criteria                    = Column(String)
    gender                      = Column(String)
    minimum_age                 = Column(String)
    maximum_age                 = Column(String)
    healthy_volunteers          = Column(String)
    population                  = Column(String)
    gender_description          = Column(String)
    gender_based                = Column(String)
    adult                       = Column(String)
    child                       = Column(String)
    older_adult                 = Column(String)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), server_default='{}')
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    



class KitsaIESplit(Base):
    __tablename__ = 'kitsa_ie_split'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', 'criteria_type', 'criteria_id', name='uq_kitsa_ie_split'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)
    criteria_type               = Column(String, nullable=False)
    criteria_id                 = Column(Integer, nullable=False)

    criteria_text               = Column(String)
    criteria_weight             = Column(Float)
    query_mapping_relation      = Column(String)
    query_mapping_description   = Column(String)
    criteria_info               = Column(postgresql.JSONB, server_default='{}')
    criteria_run_mechanism      = Column(postgresql.JSONB, server_default='{}')

    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}



class IEQueryMapping(Base):
    __tablename__ = 'kitsa_ie_query_mapping'
    __table_args__ = (UniqueConstraint('criteria_type', 'criteria_id', 'criteria_text', 'query_id', 'query_heading', 'query_text', 'nct_id', 'version_id', name='uq_kitsa_ie_query_mapping'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    criteria_type                   = Column(String, nullable=False)
    criteria_id                     = Column(Integer, nullable=False)
    criteria_text                   = Column(String, nullable=False)
    query_id                        = Column(Integer, nullable=False)
    query_heading                   = Column(String, nullable=False)
    query_text                      = Column(String, nullable=False)
    nct_id                          = Column(String, nullable=False)
    version_id                      = Column(Integer, nullable=False)

    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    


class QueryRegistry(Base):
    __tablename__ = 'kitsa_ie_query_registry'
    __table_args__ = (UniqueConstraint('query_id', name='uq_kitsa_ie_query_registry'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    query_id                        = Column(Integer, nullable=False)

    query_heading                   = Column(String)
    query_text                      = Column(String)
    query_text_hash                 = Column(String)
    query_info                      = Column(postgresql.JSONB, server_default='{}')
    query_run_mechanism             = Column(postgresql.JSONB, server_default='{}')

    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class IEInterimGlobalCode(Base):
    __tablename__ = 'kitsa_ie_interim_global_code'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', name='uq_kitsa_ie_interim_global_code'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)

    query_title                 = Column(String)
    query                       = Column(postgresql.JSONB, server_default='{}')
    query_display               = Column(String)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), server_default='{}')
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    # Metadata
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class IEInterimLocalCode(Base):
    __tablename__ = 'kitsa_ie_interim_local_code'
    __table_args__ = (UniqueConstraint('org_id', 'nct_id', 'version_id', name='uq_kitsa_ie_interim_local_code'), {'schema': 'kitsa'})

    id = Column(BigInteger, primary_key=True, autoincrement=True)    

    org_id                      = Column(String, nullable=False)
    nct_id                      = Column(String, nullable=False)
    version_id                  = Column(Integer, nullable=False)

    query_title                 = Column(String)
    query                       = Column(postgresql.JSONB, server_default='{}')
    query_display               = Column(String)

    notes                       = Column(String)
    tags                        = Column(ARRAY(String), server_default='{}')
    additional_info             = Column(postgresql.JSONB, server_default='{}')

    # Metadata
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}