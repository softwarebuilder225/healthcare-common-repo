import os
from string      import Template
from sqlalchemy.dialects.postgresql         import insert

from sqlalchemy                             import text

from util_postgres                          import publish_error_message, publish_success_message
from sqlalchemy_models.insites              import InsiteLayers


def create_layers(session, geoserver_manager, org_id, nct_id, pg_table, layer_type, layer_label, schema = 'insites'):
    try:
        

        ##############################################################
        # Create / Get Layers
        ##############################################################

        layer_name              = pg_table
        layer_id                = f"{geoserver_manager.geoserver_workspace}:{pg_table}"

        if schema == 'kitsa':
            layer_store = geoserver_manager.kitsa_ds_store
        else:
            layer_store = geoserver_manager.insites_ds_store


        print(f"NOTE: Attempting to create layer: {layer_name} in geoserver")
        try:
            if layer_id not in [x.name for x in geoserver_manager.all_layers]:
                layer = geoserver_manager.cat.publish_featuretype(name=layer_name,
                                                store=layer_store,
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

            output_dic = { "org_id": org_id
                            ,"nct_id": nct_id
                            ,"layer_type": layer_type
                            ,"layer_id": layer_id
                            ,"layer_label": layer_label
                        }
            stmt = insert(InsiteLayers).values(output_dic)
            stmt = stmt.on_conflict_do_update(index_elements=['org_id', 'nct_id', 'layer_id', 'layer_type'],
                                            set_=output_dic)            
            session.execute(stmt)


            print(f"NOTE: Dynamic Layer: {layer_name} entry inserted in kitsa.kitsa_insite_layers table")

        except Exception as err:
            print(f"NOTE: Layer ID {layer_id} cannot be created: {str(err)} in Geoserver. Run the program again")

        
        session.commit()

        return publish_success_message("Layers Initialized Successfully")
    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg
    finally:
        session.close()