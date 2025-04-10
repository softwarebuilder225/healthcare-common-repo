import boto3
import botocore


def rds_connect_param(project_name, stage, env_region, type='portal'):

    # RDS Connection Details 
    ssm_client                      = boto3.client('ssm', region_name=env_region)
    secret_manager_arn              = ssm_client.get_parameter(Name=f'/{project_name}/{stage}/{type}/cdk/rds_pgdb/secret_arn').get('Parameter',{}).get('Value')
    secrets_manager_client          = botocore.session.get_session().create_client('secretsmanager',region_name = env_region)
    secret_response                 = secrets_manager_client.get_secret_value(SecretId=secret_manager_arn)
    secret                          = eval(secret_response['SecretString'])

    rds_pg_proxy_host               = ssm_client.get_parameter(Name=f'/{project_name}/{stage}/{type}/cdk/rds_pgdb/proxy_endpoint').get('Parameter',{}).get('Value')
    rds_pg_user                     = secret.get('username')
    rds_pg_password                 = secret.get('password')
    rds_pg_dbname                   = secret.get('dbname')
    rds_pg_port                     = 5432


    return rds_pg_proxy_host, rds_pg_user, rds_pg_password, rds_pg_dbname, rds_pg_port
