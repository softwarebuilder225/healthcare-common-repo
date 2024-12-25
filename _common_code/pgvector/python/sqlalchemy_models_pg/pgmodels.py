from sqlalchemy.orm                     import DeclarativeBase
from pgvector.sqlalchemy                import Vector
from sqlalchemy_models.my_volunteers    import MyVolunteersNotes
from sqlalchemy                         import Column, String, Boolean, Integer, ForeignKey, UniqueConstraint, ARRAY, DateTime, func


class Base(DeclarativeBase):
    pass


class QueryRegistryEmbeddings(Base):
    __tablename__ = 'kitsa_query_registry_embeddings'
    __table_args__ = (UniqueConstraint('query_id', 'embedding_model_name', name='uq_kitsa_query_registry_embeddings'), {'schema': 'kitsa'})

    id                              = Column(Integer, primary_key=True, autoincrement=True)
    query_id                        = Column(Integer, primary_key=True)
    embedding_model_name            = Column(String, primary_key=True)
    query_token_length              = Column(Integer)
    query_text_hash                 = Column(String)
    query_embeddings_1024           = Column(Vector(1024))
    embedding_model_length          = Column(Integer)
    last_updated_user_id            = Column(String)
    last_updated_timestamp          = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class MyVolunteersNotesEmbeddings(Base):
    __tablename__ = 'kitsa_my_volunteers_notes_embeddings'
    __table_args__ = (UniqueConstraint('org_id', 'volunteer_id', 'clinical_notes_display_id', 'chunk_id', 'embedding_model_name', name='uq_kitsa_my_volunteers_notes_embeddings'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, ForeignKey(MyVolunteersNotes.org_id), primary_key=True)
    volunteer_id                = Column(String, ForeignKey(MyVolunteersNotes.volunteer_id), primary_key=True)
    clinical_notes_display_id   = Column(Integer, ForeignKey(MyVolunteersNotes.clinical_notes_display_id), primary_key=True)
    clinical_notes_token_count  = Column(Integer)
    clinical_notes_text_hash    = Column(String)
    chunk_id                    = Column(Integer, primary_key=True)
    chunk_text                  = Column(String)
    chunk_start                 = Column(Integer)
    chunk_token_count           = Column(Integer)
    chunk_embeddings_1024       = Column(Vector(1024))
    embedding_model_name        = Column(String, primary_key=True)
    embedding_model_length      = Column(Integer)
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class KitsaCtgovStudiesEmbed(Base):
    __tablename__ = 'kitsa_ctgov_studies_embeddings'
    __table_args__ = (UniqueConstraint('nct_id', 'embedding_model_name', name='uq_kitsa_ctgov_studies_embeddings'), {'schema': 'kitsa'})

    nct_id                      = Column(String, primary_key=True)
    embedding_model_name        = Column(String, primary_key=True) 
    embedding_model_length      = Column(Integer)
    trial_info_hash             = Column(String)
    trial_info_embeddings_1024  = Column(Vector(1024))
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())