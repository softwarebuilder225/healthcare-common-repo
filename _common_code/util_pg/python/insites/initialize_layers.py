import os
from string      import Template

from sqlalchemy                             import text

from util_postgres                          import publish_error_message, publish_success_message
from insites.layer_utils                    import GeoServerManager
from sqlalchemy_models.insites              import InsiteLayers


def initialize_layers(e, org_id, session, init = False):
    try:

        ##############################################################
        # Get List of InSites Layers
        ##############################################################
        existing_published_layers = []
        insite_layers_list = session.query(InsiteLayers).filter_by(org_id=org_id).all()
        if len(insite_layers_list) > 0:
            existing_published_layers = [rec.layer_id for rec in insite_layers_list]
        
        ##############################################################
        # Initialize GeoServer Manager
        ##############################################################
        geoserver_manager = GeoServerManager(e)

        ##############################################################
        # Create / Get Layers
        ##############################################################

        insert_insite_layers_list = []

        # Layer for org recruiting facilities
        insites_layer_schema = 'insites'
        layer_name = f"insit_{org_id.lower()}"
        layer_id = f"{geoserver_manager.geoserver_workspace}:{layer_name}"

        print(f"NOTE: Creating Layer Table: {layer_name} in schema {insites_layer_schema}")
        sql_path = f"{os.path.dirname(os.path.realpath(__file__))}/sql/insites_layer_table.sql"
        with open(sql_path, 'r') as fp:
            sql = fp.read()
        sql_query = Template(sql).substitute(schema_name = insites_layer_schema, table_name= layer_name)
        session.execute(text(sql_query))

        print(f"NOTE: Attempting to create layer: {layer_name} in geoserver")
        try:
            if layer_id not in [x.name for x in geoserver_manager.all_layers]:
                layer = geoserver_manager.cat.publish_featuretype(name=layer_name,
                                                store=geoserver_manager.insites_ds_store,
                                                native_crs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}",
                                                srs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}"
                                                )
                layer.title      = layer_name
                layer.keywords   = [layer_name]
                layer.advertised = True
                geoserver_manager.cat.save(layer)
                print(f"NOTE: Layer: {layer_name} created successfully in geoserver")
            else:
                print(f"NOTE: Layer: {layer_name} already exists in geoserver")

            if  layer_id not in existing_published_layers:
                output_dic = { "org_id": org_id
                              ,"nct_id": "__all__"
                              ,"layer_type": 'dynamic'
                              ,"layer_id": layer_id
                              ,"layer_label": 'Selected Recruiting Facilities'
                            }
                    
                insert_insite_layers_list.append(output_dic)
                print(f"NOTE: Dynamic Layer: {layer_name} entry inserted in kitsa.kitsa_insite_layers table")
            else:
                print(f"NOTE: Dynamic Layer: {layer_name} already exists in kitsa.kitsa_insite_layers table")

        except Exception as err:
            print(f"NOTE: Layer ID {layer_id} cannot be created: {str(err)} in Geoserver. Run the program again")

        
        ##############################################################
        # Layer for all recruiting facilities
        ##############################################################

        layer_name = "geodetails"
        layer_id = f"{geoserver_manager.geoserver_workspace}:{layer_name}"
        print(f"NOTE: Attempting to creating Layer: {layer_id} in Geoserver")
        try:
            if  layer_id not in [x.name for x in geoserver_manager.all_layers]:
                layer = geoserver_manager.cat.publish_featuretype(name=layer_name,
                                            store=geoserver_manager.kitsa_ds_store,
                                            native_crs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}",
                                            srs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}"
                                            )
                layer.title = layer_name
                layer.keywords = [layer_name]
                layer.advertised = True
                geoserver_manager.cat.save(layer)
                print(f"NOTE: Layer: {layer_name} created successfully in geoserver")
            else:
                print(f"NOTE: Layer: {layer_name} already exists in geoserver")

            if  layer_id not in existing_published_layers:
                output_dic = { "org_id": org_id
                              ,"nct_id": '__all__'
                              ,"layer_id": layer_id
                              ,"layer_label": 'All Recruiting Facilities from ct.gov'
                              ,"layer_type": 'dynamic'
                            }                    
                insert_insite_layers_list.append(output_dic)
                print(f"NOTE: Dynamic Layer: {layer_name} entry inserted in kitsa.kitsa_insite_layers table")
            else:
                print(f"NOTE: Dynamic Layer: {layer_name} already exists in kitsa.kitsa_insite_layers table")


        except Exception as err:
            print(f"NOTE: Layer ID {layer_id} cannot be created: ", str(err))
        
        for layers in insert_insite_layers_list:
            session.query(InsiteLayers).filter_by(org_id=org_id,layer_id=layers.get('layer_id')).delete()
            session.add(InsiteLayers(**layers))
        
        
        ##############################################################
        # Layer for Map Overlays
        ##############################################################
        
        insert_insite_map_overlay_layers_list = []
        
        map_overlay_layer_names = [
            "2015_2019_acs_cbsa",
            "2015_2019_acs_counties",
            "2016_2020_county_cancer_profiles",
            "2019_world_bank_health_indicators",
            "2021_nvss_mortality",
            "2022_nvss_natality",
            "us_states_population"
        ]

        for layer_name in map_overlay_layer_names:
            layer_id = f"{geoserver_manager.geoserver_workspace}:{layer_name}"
            print(f"NOTE: Attempting to creating Layer: {layer_id} in Geoserver")
            try:
                if layer_id not in [x.name for x in geoserver_manager.all_layers]:
                    layer = geoserver_manager.cat.publish_featuretype(
                        name=layer_name,
                        store=geoserver_manager.insites_ds_store,
                        native_crs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}",
                        srs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}"
                    )
                    layer.title = layer_name
                    layer.keywords = [layer_name]
                    layer.advertised = True
                    geoserver_manager.cat.save(layer)
                    print(f"NOTE: Layer: {layer_name} created successfully in geoserver")
                else:
                    print(f"NOTE: Layer: {layer_name} already exists in geoserver")

                if layer_id not in existing_published_layers:
                    output_dic = {
                        "org_id": org_id,
                        "nct_id": '__all__',
                        "layer_id": layer_id,
                        "layer_label": layer_name.replace('_', ' ').title(),  # Creates a more readable label
                        "layer_type": 'map_overlay'
                    }                    
                    insert_insite_map_overlay_layers_list.append(output_dic)
                    print(f"NOTE: Map Overlay Layer: {layer_name} entry inserted in kitsa.kitsa_insites_map_overlay_layers table")
                else:
                    print(f"NOTE: Map Overlay Layer: {layer_name} already exists in kitsa.kitsa_insites_map_overlay_layers table")

            except Exception as err:
                print(f"NOTE: Layer ID {layer_id} cannot be created: ", str(err))


        # insert the layers into db (kitsa_insites_map_overlay_layers) here, so we can retrieve the map overlay layer list.
        # for layers in insert_insite_map_overlay_layers_list
        #     session.query(InsiteLayers).filter_by(org_id=org_id,layer_id=layers.get('layer_id')).delete()
        #     session.add(InsiteLayers(**layers))
        
        
        session.commit()

        return publish_success_message("Layers Initialized Successfully")
    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg
    finally:
        session.close()
