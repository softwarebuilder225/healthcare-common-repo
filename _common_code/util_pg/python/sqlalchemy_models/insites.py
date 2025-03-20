from geoalchemy2            import Geometry
from sqlalchemy.orm         import DeclarativeBase
from sqlalchemy             import Column, String, Index, Boolean, ARRAY, Integer, Float


class Base(DeclarativeBase):
    pass


class KitsaMatchResults(Base):
    __tablename__ = 'kitsa_match_results'
    __table_args__ = {'schema': 'kitsa'}

    org_id              = Column(String, primary_key=True)
    nct_id              = Column(String, primary_key=True)
    volunteer_id        = Column(String, primary_key=True)
    facility_name_id    = Column(String, primary_key=True)
    match               = Column(Boolean)



class InsiteLayers(Base):
    __tablename__ = 'kitsa_insite_layers'
    __table_args__ = {'schema': 'kitsa'}
    org_id              = Column(String, primary_key=True)
    nct_id              = Column(String, primary_key=True)
    layer_id            = Column(String, primary_key=True)
    layer_type          = Column(String, primary_key=True)
    layer_label         = Column(String)
    layer_description   = Column(String)


class InsitesDashboard(Base):
    __tablename__ = 'kitsa_insites_dashboard'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                  = Column(String, primary_key=True)
    eligibility_version_id  = Column(Integer, primary_key=True)
    facility_name_id        = Column(String, primary_key=True)
    geom                    = Column(Geometry(geometry_type='POINT', srid=4326))

    latitude            = Column(Float)
    longitude           = Column(Float)
    name                = Column(String)
    address1            = Column(String)
    address2            = Column(String)
    city                = Column(String)
    state               = Column(String)
    zip                 = Column(String)
    country             = Column(String)

    conditions          = Column(ARRAY(String), server_default='{}')

    total_patients          = Column(Integer)
    total_eligible_patients = Column(Integer)
    total_active_trials     = Column(Integer)


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}
    


class InsitesStatisticsIE(Base):
    __tablename__ = 'kitsa_insites_statistics_ie'
    __table_args__ = {'schema': 'kitsa'}

    nct_id                  = Column(String,  primary_key=True)
    eligibility_version_id  = Column(Integer, primary_key=True)
    criteria_type           = Column(String,  primary_key=True)
    criteria_id             = Column(Integer, primary_key=True)
    match                   = Column(String,  primary_key=True)
    criteria_text           = Column(String)
    count_patients          = Column(Integer)


    def as_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}