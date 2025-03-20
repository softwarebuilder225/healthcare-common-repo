from sqlalchemy.orm             import DeclarativeBase, relationship
from sqlalchemy                 import Column, String, Integer, ForeignKey, UniqueConstraint, ARRAY, DateTime, Boolean
from sqlalchemy.dialects        import postgresql
from sqlalchemy.sql             import func
from sqlalchemy_models.users    import Org


class Base(DeclarativeBase):
    pass


class SiteOrgRelation(Base):
    __tablename__ = 'kitsa_site_org_relation'
    __table_args__ = (UniqueConstraint('org_id', 'parent_org_id', name='uq_kitsa_site_org_relation'), {'schema': 'kitsa'})

    id                        = Column(Integer, primary_key=True, autoincrement=True)
    org_id                    = Column(String, ForeignKey(Org.org_id), primary_key=True)
    parent_org_id             = Column(String, ForeignKey(Org.org_id), primary_key=True)
    form_id                   = Column(ARRAY(Integer), server_default='{}')
    form_status               = Column(postgresql.JSONB, server_default='{}')
    completed                 = Column(Boolean)
    facility_name_id          = Column(String)
    notes                     = Column(ARRAY(postgresql.JSONB), server_default='{}')
    last_updated_user_id      = Column(String)
    last_updated_timestamp    = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class SiteQsResponses(Base):
    __tablename__ = 'kitsa_site_qs_responses'
    __table_args__ = (UniqueConstraint('org_id', 'form_id', name='uq_kitsa_site_qs_responses'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    org_id                      = Column(String, primary_key=True)
    form_id                     = Column(Integer, primary_key=True)
    form_name                   = Column(String)    
    response                    = Column(postgresql.JSONB, server_default='{}')
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    

class SiteQsRegistry(Base):
    __tablename__ = 'kitsa_site_qs_registry'
    __table_args__ = (UniqueConstraint('qs_id', name='uq_kitsa_site_qs_registry'), {'schema': 'kitsa'})

    id                          = Column(Integer, primary_key=True, autoincrement=True)
    qs_id                       = Column(String, primary_key=True)
    category                    = Column(String)
    subcategory                 = Column(String)
    qstext                      = Column(String)
    properties                  = Column(postgresql.JSONB, server_default='{}')
    last_updated_user_id        = Column(String)
    last_updated_timestamp      = Column(DateTime, server_default=func.now(), onupdate=func.now())

    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
