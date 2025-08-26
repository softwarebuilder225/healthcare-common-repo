from sqlalchemy import Column, String, Float, BigInteger, Integer, Boolean, UniqueConstraint , JSON, ForeignKey
from geoalchemy2 import Geometry
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from common.sqlalchemy_models.base_class import Base


##############################################################################
# Layer Metadata Data Model
##############################################################################

class LayerGroupList(Base):
    __tablename__ = '_layer_group_list'
    __table_args__ = (
        UniqueConstraint('layer_group_name', name='uq_layer_group_list'),
        {'schema': 'map_layers'}
    )
    
    id                  = Column(Integer, primary_key=True, autoincrement=True)
    layer_group_name    = Column(String(100), nullable=False)

    # Relationships
    layers              = relationship("LayerList", back_populates="layer_group", cascade="all, delete-orphan")
    org_accesses        = relationship("GroupOrgAccess", back_populates="layer_group", cascade="all, delete-orphan")

class LayerList(Base):
    __tablename__ = '_layer_list'
    __table_args__ = (
        UniqueConstraint('name',"l1_v_value","l2_v_value","l3_v_value", name='uq_layer_list'),
        {'schema': 'map_layers'}
    )

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    layer_table_name    = Column(String(100), nullable=False)
    layer_group_id      = Column(Integer, ForeignKey("map_layers._layer_group_list.id", ondelete="CASCADE"), nullable=False)
    name                = Column(String(100), nullable=False)  # Human-readable name
    map_properties      = Column(JSONB, nullable=False, default={})
    is_active           = Column(Boolean, nullable=False, default=True)
    is_public           = Column(Boolean, nullable=False, default=False)
    l1_id               = Column(String(100))
    l1_name             = Column(String(100))
    l1_v_value          = Column(String(255))
    l1_v_label          = Column(String(255))
    l2_id               = Column(String(100))
    l2_name             = Column(String(100))
    l2_v_value          = Column(String(255))
    l2_v_label          = Column(String(255))
    l3_id               = Column(String(100))
    l3_name             = Column(String(100))
    l3_v_value          = Column(String(255))
    l3_v_label          = Column(String(255))

    # Relationships
    layer_group         = relationship("LayerGroupList", back_populates="layers")


##############################################################################
# Organization Layer Access Data Model
##############################################################################

class GroupOrgAccess(Base):
    __tablename__ = '_group_org_access'
    __table_args__ = (
        UniqueConstraint('org_id', 'layer_group_id', name='uq_layer_org_access'),
        {'schema': 'map_layers'}
    )

    id             = Column(Integer, primary_key=True, autoincrement=True)
    org_id         = Column(Integer, ForeignKey("users.organizations.id", ondelete="CASCADE"),nullable=False)
    layer_group_id = Column(Integer, ForeignKey("map_layers._layer_group_list.id", ondelete="CASCADE"),nullable=False)

    # Relationships
    layer_group     = relationship("LayerGroupList", back_populates="org_accesses")
    organization    = relationship("Organization", back_populates="layer_accesses")

##############################################################################
# Reference Metadata Data Model
##############################################################################


class RefMetadataColumn(Base):
    __tablename__ = '_ref_metadata_column'
    __table_args__ = (
        UniqueConstraint('table_name', 'col_name', name='uq_ref_metadata_column'),
        {'schema': 'map_layers'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    table_name              = Column(String(255), nullable=False)
    col_name                = Column(String(255), nullable=False)
    display_name            = Column(String(255), nullable=False)
    description             = Column(String(512))


class RefMetadataValue(Base):
    __tablename__ = '_ref_metadata_value'
    __table_args__ = (
        UniqueConstraint('table_name', 'col_name', 'col_code', name='uq_ref_metadata_value'),
        {'schema': 'map_layers'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    table_name              = Column(String(255), nullable=False)
    col_name                = Column(String(255), nullable=False)
    col_code                = Column(Integer, nullable=False)
    col_decode              = Column(String(512), nullable=False)
    description             = Column(String(512))


class RefUSCounty(Base):
    __tablename__ = '_ref_us_counties'
    __table_args__ = (
        UniqueConstraint('year', 'fips_id', name='uq_ref_us_counties'),
        {'schema': 'map_layers'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    year                    = Column(Integer, nullable=False)
    fips_id                 = Column(String(20), nullable=False)

    state_fips              = Column(String(20))
    county_fips             = Column(String(20))
    county_gnis_id          = Column(String(20))
    geoid_full              = Column(String(20))
    county_name_short       = Column(String(100))
    county_name_full        = Column(String(255))
    legal_stat_area_code    = Column(String(20))
    fips_class_code         = Column(String(20))
    feature_class_code      = Column(String(20))
    csa_code                = Column(String(20))
    cbsa_code               = Column(String(20))
    metro_division_code     = Column(String(20))
    function_status         = Column(String(20))
    land_area_sqm           = Column(BigInteger)
    water_area_sqm          = Column(BigInteger)
    centroid_latitude       = Column(Float)
    centroid_longitude      = Column(Float)
    state_abbr              = Column(String(20))
    state_name              = Column(String(100))
    # Geometry column
    geometry                = Column(Geometry(geometry_type='MULTIPOLYGON', srid=4326))


##############################################################################
# Disease Claims Data Model
##############################################################################

class USCountyDiseaseClaimICD10(Base):
    __tablename__ = 'us_county_disease_claims_icd10'
    __table_args__ = (
        UniqueConstraint('claim_year', 'hq_county', 'icd10_code', name='uq_us_county_disease_claims_icd10'),
        {'schema': 'map_layers'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    claim_year              = Column(Integer)
    hq_county               = Column(String(255))
    state_abbr              = Column(String(20))
    county_name_short       = Column(String(255))
    cancer_type             = Column(String(255))
    icd10_code              = Column(String(20))
    icd10_description       = Column(String(512))
    claims                  = Column(Integer)
    patients                = Column(Integer)
    icd_claim_category      = Column(Integer)


class USCountyDiseaseClaimICD10Layer(Base):
    __tablename__ = 'us_county_disease_claims_icd10_layer'
    __table_args__ = (
        UniqueConstraint('claim_year', 'fips_id', 'icd10_code', name='uq_us_county_disease_claims_icd10_layer'),
        {'schema': 'map_layers'}
    )

    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    claim_year              = Column(Integer)
    fips_id                 = Column(String(20))
    state_abbr              = Column(String(20))
    county_name_short       = Column(String(255))
    cancer_type             = Column(String(255))
    icd10_code              = Column(String(20))
    icd10_description       = Column(String(512))
    claims                  = Column(Integer)
    patients                = Column(Integer)
    icd_claim_category      = Column(Integer)
    geometry                = Column(Geometry(geometry_type='MULTIPOLYGON', srid=4326))


##############################################################################
# US County Demographics Data Model
##############################################################################

class USCountyDemographicsLayer(Base):
    __tablename__ = 'us_county_demographics_layer'
    __table_args__ = (
        UniqueConstraint('year', 'fips_id', 'agegrp', name='uq_us_county_demographics_layer'),
        {'schema': 'map_layers'}
    )
    
    id                      = Column(BigInteger, primary_key=True, autoincrement=True)
    year                    = Column(Integer, nullable=False)
    fips_id                 = Column(String(20), nullable=False)
    state                   = Column(BigInteger, nullable=False)
    county                  = Column(BigInteger, nullable=False)
    stname                  = Column(String(255), nullable=False)
    ctyname                 = Column(String(255), nullable=False)
    agegrp                  = Column(Integer, nullable=False)
    tot_pop                 = Column(Integer)
    tot_male                = Column(Integer)
    tot_female              = Column(Integer)
    wa_male                 = Column(Integer)
    wa_female               = Column(Integer)
    ba_male                 = Column(Integer)
    ba_female               = Column(Integer)
    ia_male                 = Column(Integer)
    ia_female               = Column(Integer)
    aa_male                 = Column(Integer)
    aa_female               = Column(Integer)
    h_male                  = Column(Integer)
    h_female                = Column(Integer)
    hwa_male                = Column(Integer)
    hwa_female              = Column(Integer)
    hba_male                = Column(Integer)
    hba_female              = Column(Integer)
    hia_male                = Column(Integer)
    hia_female              = Column(Integer)
    geometry                = Column(Geometry(geometry_type='MULTIPOLYGON', srid=4326))