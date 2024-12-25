

def make_ds_connection_parameters(rds_pg_proxy_host, rds_pg_port, rds_pg_dbname, rds_pg_user, rds_pg_password, rds_pg_schema):

    connection_parameters = {
        'host': rds_pg_proxy_host,
        'port': rds_pg_port,
        'database': rds_pg_dbname,
        'user': rds_pg_user,
        'passwd': rds_pg_password,
        'schema': rds_pg_schema,
        'dbtype': 'postgis',
        'Expose primary keys': 'false',
        'max connections': 10,
        'min connections': 1,
        'fetch size': 1000,
        'Batch insert size': 1,
        'Connection timeout': 20,
        'validate connections': 'true',
        'Test while idle': 'true',
        'Evictor run periodicity': 300,
        'Max connection idle time': 300,
        'Evictor tests per run': 3,
        'Loose bbox': 'true',
        'Estimated extends': 'true',
        'SSL mode': 'PREFER',
        'preparedStatements': 'false',
        'Max open prepared statements': 50,
        'encode functions': 'true',
        'Support on the fly geometry simplification': 'true'
    }

    return connection_parameters