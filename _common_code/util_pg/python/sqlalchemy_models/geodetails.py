from geoalchemy2    import Geometry
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy     import Column, Integer, String, Index, Float, Boolean, ARRAY
from sqlalchemy.dialects  import postgresql



class Base(DeclarativeBase):
    pass


class GeoDetails(Base):
    __tablename__ = 'geodetails'
    __table_args__ = {'schema': 'kitsa'}

    geom_id             = Column(Integer, primary_key=True)
    facility_name_id_pk = Column(String,  primary_key=True)
    facility_name_id    = Column(String)
    geom                = Column(Geometry(geometry_type='POINT', srid=4326))
    latitude            = Column(Float)
    longitude           = Column(Float)
    
    name                = Column(String)
    address1            = Column(String)
    address2            = Column(String)
    city                = Column(String)
    state               = Column(String)
    zip                 = Column(String)
    country             = Column(String)
    
    geocoding_provider  = Column(String)
    precise             = Column(Boolean)
    geocoding_details   = Column(postgresql.JSONB, server_default='{}')




class MasterGeoDetails(Base):
    __tablename__ = 'master_geodetails'
    __table_args__ = {'schema': 'kitsa'}

    geom_id             = Column(Integer, primary_key=True, autoincrement=True)
    facility_name_id    = Column(String, primary_key=True)
    geom                = Column(Geometry(geometry_type='POINT', srid=4326))
    latitude            = Column(Float)
    longitude           = Column(Float)
    
    name                = Column(String)
    address1            = Column(String)
    address2            = Column(String)
    city                = Column(String)
    state               = Column(String)
    zip                 = Column(String)
    country             = Column(String)
    
    geocoding_provider  = Column(String)
    precise             = Column(Boolean)
    geocoding_details   = Column(postgresql.JSONB, server_default='{}')


class MissingMasterGeoDetails(Base):
    __tablename__ = 'missing_master_geodetails'
    __table_args__ = {'schema': 'kitsa'}
   
    facility_name_id    = Column(String, primary_key=True)
    
    name                = Column(String)
    address1            = Column(String)
    address2            = Column(String)
    city                = Column(String)
    state               = Column(String)
    zip                 = Column(String)
    country             = Column(String)