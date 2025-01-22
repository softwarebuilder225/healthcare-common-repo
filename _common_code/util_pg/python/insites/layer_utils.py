# layer_utils.py

import boto3
from geoserver.catalog import Catalog
from rds_connect_param import rds_connect_param
from insites.make_ds_connection_parameters import make_ds_connection_parameters

class GeoServerManager:
    def __init__(self, env):
        self.env = env
        self.geoserver_username  = 'admin'
        self.geoserver_password  = 'geoserver'
        self.geoserver_workspace = 'kitsa'
        
        self.kitsa_ds_store_name = "kitsa"
        self.kitsa_pg_schema     = 'kitsa'
        
        self.insites_ds_store_name = "insites"
        self.insites_pg_schema     = 'insites'
        
        self.cat                                    = self._initialize_catalog()
        self.all_layers                             = self.cat.get_layers()
        self.workspace                              = self._initialize_workspace()
        self.kitsa_ds_store, self.insites_ds_store  = self._initialize_datastores()

    def _initialize_catalog(self):
        ssm_client = boto3.client('ssm', region_name=self.env.env_region)
        ec2_geoserver_host = ssm_client.get_parameter(Name=f'/{self.env.project_name}/{self.env.stage}/cdk/geoserver/ec2_instance_public_dns_name'
                                                      ).get('Parameter').get('Value')
        
        geoserver_host = f'http://{ec2_geoserver_host}/geoserver'
        return Catalog(f"{geoserver_host}/rest/", self.geoserver_username, self.geoserver_password)

    def _initialize_workspace(self):
        try:
            workspace = self.cat.get_workspace(self.geoserver_workspace)
        except Exception as e:
            print("NOTE: Workspace not found: ", str(e))
            workspace = None
            
        if workspace is None:
            print("NOTE: Creating New Workspace")
            workspace = self.cat.create_workspace(self.geoserver_workspace, 'https://kitsa.ai')
            
        return workspace

    def _initialize_datastores(self):
        kitsa_ds_store = self.cat.get_store(name=self.kitsa_ds_store_name, workspace=self.workspace)
        insites_ds_store = self.cat.get_store(name=self.insites_ds_store_name, workspace=self.workspace)

        if kitsa_ds_store is None:
            kitsa_ds_store = self._create_datastore(
                self.kitsa_ds_store_name,
                self.kitsa_pg_schema
            )

        if insites_ds_store is None:
            insites_ds_store = self._create_datastore(
                self.insites_ds_store_name,
                self.insites_pg_schema
            )

        return kitsa_ds_store, insites_ds_store

    def _create_datastore(self, store_name, schema):
        print(f"NOTE: Creating Data Store: {store_name}")
        rds_pg_proxy_host, rds_pg_user, rds_pg_password, rds_pg_dbname, rds_pg_port = rds_connect_param(
            self.env.project_name,
            self.env.stage,
            self.env.env_region
        )

        store = self.cat.create_datastore(workspace=self.workspace, name=store_name)
        connection_parameters = make_ds_connection_parameters(
            rds_pg_proxy_host,
            rds_pg_port,
            rds_pg_dbname,
            rds_pg_user,
            rds_pg_password,
            schema
        )
        store.connection_parameters.update(connection_parameters)
        self.cat.save(store)
        assert store.enabled
        return store
