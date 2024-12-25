import os
import boto3
from string      import Template

from sqlalchemy                             import desc, and_, text
from geoserver.catalog                      import Catalog

from util_general                           import run_query
from util_postgres                          import publish_error_message, publish_success_message
from rds_connect_param                      import rds_connect_param
from insites.make_ds_connection_parameters  import make_ds_connection_parameters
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
        # GeoServer Connection Parameters#
        ##############################################################
    
        ssm_client                      = boto3.client('ssm', region_name=e.env_region)
        ec2_geoserver_host              = ssm_client.get_parameter(Name=f'/{e.project_name}/{e.stage}/cdk/geoserver/ec2_instance_public_dns_name').get('Parameter').get('Value')
        geoserver_host                  = f'http://{ec2_geoserver_host}/geoserver'
        geoserver_username              = 'admin'
        geoserver_password              = 'geoserver'
        geoserver_workspace             = 'kitsa'

        kitsa_ds_store_name             = "kitsa"
        kitsa_pg_schema                 = 'kitsa'

        insites_ds_store_name           = "insites"
        insites_pg_schema               = 'insites'

        cat                             = Catalog(f"{geoserver_host}/rest/", geoserver_username, geoserver_password)
        all_layers                      = cat.get_layers()


        ##############################################################
        # Create / Get Workspace
        ##############################################################
        try:
            workspace = cat.get_workspace(geoserver_workspace)
        except Exception as e:
            print("NOTE: Workspace not found: ", str(e))
            workspace = None
        if workspace is None:
            print("NOTE: Creating New Workspace")
            workspace = cat.create_workspace(geoserver_workspace, 'https://kitsa.ai')

        ##############################################################
        # Create / Get datastores
        ##############################################################

        
        kitsa_ds_store = cat.get_store(name=kitsa_ds_store_name, workspace=workspace)

        if kitsa_ds_store is None:
            print(f"NOTE: Creating Data Store: {kitsa_ds_store_name}")
            rds_pg_proxy_host, rds_pg_user, rds_pg_password, rds_pg_dbname, rds_pg_port = rds_connect_param(e.project_name, e.stage, e.env_region)

            kitsa_ds_store = cat.create_datastore(workspace=workspace, name=kitsa_ds_store_name)
            connection_parameters = make_ds_connection_parameters(rds_pg_proxy_host, rds_pg_port, rds_pg_dbname, rds_pg_user, rds_pg_password, kitsa_pg_schema)
            kitsa_ds_store.connection_parameters.update(connection_parameters)
            cat.save(kitsa_ds_store)
            assert kitsa_ds_store.enabled



        insites_ds_store = cat.get_store(name=insites_ds_store_name, workspace=workspace)

        if insites_ds_store is None:
            print(f"NOTE: Creating Data Store: {insites_ds_store_name}")
            rds_pg_proxy_host, rds_pg_user, rds_pg_password, rds_pg_dbname, rds_pg_port = rds_connect_param(e.project_name, e.stage, e.env_region)

            insites_ds_store = cat.create_datastore(workspace=workspace, name=insites_ds_store_name)
            connection_parameters = make_ds_connection_parameters(rds_pg_proxy_host, rds_pg_port, rds_pg_dbname, rds_pg_user, rds_pg_password, insites_pg_schema)
            insites_ds_store.connection_parameters.update(connection_parameters)
            cat.save(insites_ds_store)
            assert insites_ds_store.enabled

        ##############################################################
        # Create / Get Layers
        ##############################################################

        insert_insite_layers_list = []

        # Layer for org recruiting facilities
        insites_layer_schema = 'insites'
        layer_name = f"insit_{org_id.lower()}"
        layer_id = f"{geoserver_workspace}:{layer_name}"

        print(f"NOTE: Creating Layer Table: {layer_name} in schema {insites_layer_schema}")
        sql_path = f"{os.path.dirname(os.path.realpath(__file__))}/sql/insites_layer_table.sql"
        with open(sql_path, 'r') as fp:
            sql = fp.read()
        sql_query = Template(sql).substitute(schema_name = insites_layer_schema, table_name= layer_name)
        session.execute(text(sql_query))

        print(f"NOTE: Attempting to create layer: {layer_name} in geoserver")
        try:
            if layer_id not in [x.name for x in all_layers]:
                layer = cat.publish_featuretype(name=layer_name,
                                                store=insites_ds_store,
                                                native_crs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}",
                                                srs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}"
                                                )
                layer.title      = layer_name
                layer.keywords   = [layer_name]
                layer.advertised = True
                cat.save(layer)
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
        layer_id = f"{geoserver_workspace}:{layer_name}"
        print(f"NOTE: Attempting to creating Layer: {layer_id} in Geoserver")
        try:
            if  layer_id not in [x.name for x in all_layers]:
                layer = cat.publish_featuretype(name=layer_name,
                                            store=kitsa_ds_store,
                                            native_crs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}",
                                            srs=f"EPSG:{os.environ.get('EPSG_CODE', '4326')}"
                                            )
                layer.title = layer_name
                layer.keywords = [layer_name]
                layer.advertised = True
                cat.save(layer)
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
        
        session.commit()

        return publish_success_message("Layers Initialized Successfully")
    except Exception as e:
        return_msg = publish_error_message(e)
        return return_msg
    finally:
        session.close()