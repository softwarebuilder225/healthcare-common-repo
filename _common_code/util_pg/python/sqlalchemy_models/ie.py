from sqlalchemy.orm                         import DeclarativeBase
from sqlalchemy                             import Column, String, Index, Boolean, Integer, Numeric, ForeignKey, UniqueConstraint, ARRAY, JSON, DateTime, func, Float
from sqlalchemy.dialects                    import postgresql


class Base(DeclarativeBase):
    pass


class QueryRegistry(Base):
    __tablename__ = 'kitsa_query_registry'
    __table_args__ = (UniqueConstraint('query_id', name='uq_kitsa_query_registry'), {'schema': 'kitsa'})

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    query_id                        = Column(Integer, primary_key=True)
    query_heading                   = Column(String)
    query_text                      = Column(String)
    query_text_hash                 = Column(String)
    query_info                      = Column(postgresql.JSONB, server_default='{}')
    query_run_mechanism             = Column(postgresql.JSONB, server_default='{}')
    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class IEQueryMapping(Base):
    __tablename__ = 'kitsa_ie_query_mapping'
    __table_args__ = (UniqueConstraint('criteria_type', 'criteria_id', 'criteria_text', 'query_id', 'query_heading', 'query_text', 'nct_id', 'version_id', name='uq_kitsa_ie_query_mapping'), {'schema': 'kitsa'})

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    criteria_type                   = Column(String, primary_key=True)
    criteria_id                     = Column(Integer, primary_key=True)
    criteria_text                   = Column(String, primary_key=True)
    query_id                        = Column(Integer, primary_key=True)
    query_heading                   = Column(String, primary_key=True)
    query_text                      = Column(String, primary_key=True)
    nct_id                          = Column(String, primary_key=True)
    version_id                      = Column(Integer, primary_key=True)
    version_name                    = Column(String)
    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    
# Add all criteria fields in IESource so that this table becomes the source of truth for all criteria captured
# from any source and becomes a starting point for processing criteria further.
# Also to fetch basic & i/e criteria you would need to go back to the source tables in ctgov or kitsa_trials or any other sources.


class IESource(Base):
    __tablename__ = 'kitsa_ie_source'
    __table_args__ = (UniqueConstraint('nct_id', 'version_id', name='uq_kitsa_ie_source'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    version_name                = Column(String)
    source                      = Column(String)
    split_yn                    = Column(Boolean)
    query_mapped_yn             = Column(Boolean)
    query_registered_yn         = Column(Boolean)
    query_dnf_yn                = Column(Boolean)
    criteria_final_yn           = Column(Boolean)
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

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    nct_id                      = Column(String, primary_key=True)
    version_id                  = Column(Integer, primary_key=True)
    criteria_type               = Column(String, primary_key=True)
    criteria_id                 = Column(Integer, primary_key=True)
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
