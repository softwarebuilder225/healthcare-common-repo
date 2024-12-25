import boto3
import botocore
from aws_secretsmanager_caching import SecretCache, SecretCacheConfig 





def rds_connect_param(project_name, stage, env_region):

    # RDS Connection Details 
    ssm_client                      = boto3.client('ssm', region_name=env_region)
    secret_manager_arn              = ssm_client.get_parameter(Name=f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_secret_arn').get('Parameter',{}).get('Value')
    secrets_manager_client          = botocore.session.get_session().create_client('secretsmanager',region_name = env_region)
    secrets_manager_cache_config    = SecretCacheConfig()
    secrets_manager_cache           = SecretCache( config = secrets_manager_cache_config, client = secrets_manager_client)
    secret                          = eval(secrets_manager_cache.get_secret_string(secret_manager_arn))

    rds_pg_proxy_host               = ssm_client.get_parameter(Name=f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/rds_pg/rds_pg_db_proxy_endpoint').get('Parameter',{}).get('Value')
    rds_pg_user                     = secret.get('username')
    rds_pg_password                 = secret.get('password')
    rds_pg_dbname                   = secret.get('dbname')
    rds_pg_port                     = '5432'


    return rds_pg_proxy_host, rds_pg_user, rds_pg_password, rds_pg_dbname, rds_pg_port
