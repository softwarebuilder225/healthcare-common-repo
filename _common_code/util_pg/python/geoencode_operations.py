import os
from geopy.geocoders import Nominatim

from util_postgres import publish_error_message
from sqlalchemy_models.geodetails  import MasterGeoDetails, MissingMasterGeoDetails


def get_lat_long(session, project_name, location_dic, use_google_api = False):
    try:
        facility_name_id    = location_dic.get('facility_name_id')
        name                = location_dic.get('name')
        address1            = location_dic.get('address1')
        address2            = location_dic.get('address2')
        city                = location_dic.get('city')
        zip                 = location_dic.get('zip')
        state               = location_dic.get('state')
        country             = location_dic.get('country')

        ##############################################
        # Get Lat/Long from master_geodetails table
        ##############################################
        location_key = facility_name_id
        if not location_key:
            location_key = ', '.join(filter(None,[ name, address1, address2, city, zip, state, country])) 
        
        print("NOTE: Getting Latitude/ Longitude Details from PG Master Geodetails for location:", location_key)
        location_data = session.query(MasterGeoDetails).filter_by(facility_name_id  = location_key).first()

        if location_data != None:
            if location_data.latitude and location_data.longitude:
                return {
                    'location_key'  : location_key,
                    'latitude'      : location_data.latitude,
                    'longitude'     : location_data.longitude
                }

    
        ##############################################
        # Find Geodetails using Open Street API
        ##############################################

        print("NOTE: Latitude / Longitude Details does not exist for location:", location_key, " in Master Geodetails. Finding Geoencode Coordinates using open_street_api" )
        geolocator = Nominatim(timeout=60,user_agent=project_name)
        geolocation = geolocator.geocode(location_key)

        if geolocation != None:
            print("NOTE: Precise Geoencoding details found using Open Street API for location:", location_key)
            new_geo_details = MasterGeoDetails(
                facility_name_id    = location_key,
                latitude            = geolocation.latitude,
                longitude           = geolocation.longitude,
                name                = name,
                address1            = address1,
                address2            = address2,
                city                = city,
                zip                 = zip,
                state               = state,
                country             = country,
                precise             = True,
                geocoding_provider  = 'osm',
                geocoding_details = {
                    'osm_geoaddress'      : geolocation.address,
                    'osm_geoclass'        : geolocation.raw.get('class'),
                    'osm_geotype'         : geolocation.raw.get('type'),
                    'osm_geoaddresstype'  : geolocation.raw.get('addresstype'),
                    'osm_geoboundingbox'  : geolocation.raw.get('boundingbox')
                }
            )
            print(f"NOTE: Adding precise OSM geodetails for {location_key}")
            session.add(new_geo_details)
            session.commit()
            return {
                'location_key'  : location_key,
                'latitude'      : geolocation.latitude,
                'longitude'     : geolocation.longitude
            }
        
        ##############################################
        # Use Google API Key
        ##############################################
        if use_google_api:
            print("NOTE: Latitude / Longitude Details does not exist for location:", location_key, " using Open Street API. Finding Geoencode Coordinates using Google API")
            geolocation = None

            if geolocation != None:
                print("NOTE: Precise Geoencoding details found using Google API for location:", location_key)
            

        ##############################################
        # Find Imprecise Location using OSM API
        ##############################################
        print("NOTE: Latitude / Longitude Details does not exist for location:", location_key, " using Open Street API. Finding imprecise Geoencode Coordinates using Open Street API")

        imprecise_location = ', '.join(filter(None,[ city, zip, state, country])) 
        geolocation = geolocator.geocode(imprecise_location)

        if geolocation != None:
            imprecise_geo_details = MasterGeoDetails(
                facility_name_id    = location_key,
                latitude            = geolocation.latitude,
                longitude           = geolocation.longitude,
                name                = name,
                address1            = address1,
                address2            = address2,
                city                = city,
                zip                 = zip,
                state               = state,
                country             = country,
                precise             = False,
                geocoding_provider  = 'osm',
                geocoding_details = {
                    'osm_geoaddress'      : geolocation.address,
                    'osm_geoclass'        : geolocation.raw.get('class'),
                    'osm_geotype'         : geolocation.raw.get('type'),
                    'osm_geoaddresstype'  : geolocation.raw.get('addresstype'),
                    'osm_geoboundingbox'  : geolocation.raw.get('boundingbox')
                }
                )
            print(f"NOTE: Adding imprecise OSM geodetails for {location_key}")
            session.add(imprecise_geo_details)
            session.commit()
            return {
                'location_key'  : location_key,
                'latitude'      : geolocation.latitude,
                'longitude'     : geolocation.longitude
            }
        
        print("ERROR: Cannot get Lat / Long for location using APIs for: '", location_key, "'. Please find coordinates manually for locations in missing_geodetails.")
        missing_master_geo_details = session.query(MissingMasterGeoDetails).filter_by(facility_name_id  = location_key).first()
        if missing_master_geo_details == None:
            missing_geo_details = MissingMasterGeoDetails(
                facility_name_id    = location_key,
                name                = name,
                address1            = address1,
                address2            = address2,
                city                = city,
                zip                 = zip,
                state               = state,
                country             = country,
                )
            print(f"NOTE: Adding Missing geodetails entry for {location_key}")
            session.add(missing_geo_details)
            session.commit()
        
        return {
            'location_key'  : location_key,
            'latitude'      : '',
            'longitude'     : ''
        }
    except Exception as e:
        publish_error_message(e)
        return {}
