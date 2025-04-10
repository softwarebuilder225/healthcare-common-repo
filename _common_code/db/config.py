# app/db/config.py
import os
import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path

if os.environ.get("ENVIRONMENT", "").lower() != "server":
    try:
        from dotenv import load_dotenv
        # Load environment variables from .env file
        env_path = Path('.') / '.env'
        if env_path.exists():
            load_dotenv(dotenv_path=env_path)
    except ImportError:
        logging.warning("python-dotenv not installed. Environment variables must be set manually.")
else:
    logging.info("Running in server environment. Skipping dotenv loading.")

import boto3
import botocore

# Set up logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=(logging.DEBUG if os.getenv('DEBUG') == 'True' else logging.INFO))

# Global cache for parameters and secrets
class GlobalCache:
    ssm_parameters: Dict[str, str] = {}
    secrets: Dict[str, Dict[str, Any]] = {}
    boto3_clients: Dict[str, Any] = {}
    
    # Database pool configuration
    DB_POOL_CONFIG = {
        'pool_size': 5,
        'max_overflow': 2,
        'pool_timeout': 5,
        'pool_recycle': 1800,
        'pool_pre_ping': True,
        'pool_use_lifo': True
    }

def get_environment_variables() -> Dict[str, Any]:
    """Get basic environment variables"""
    return {
        'env_region'    : os.getenv("ENV_REGION", "us-east-1"),
        'project_name'  : os.getenv("PROJECT_NAME", "kitsa"),
        'stage'         : os.getenv("STAGE", "dev"),
        'type'          : os.getenv("TYPE")
    }

def get_boto3_client(service_name: str, region: Optional[str] = None) -> Any:
    """Get cached boto3 client"""
    key = f"{service_name}_{region or 'default'}"
    if key not in GlobalCache.boto3_clients:
        if region is None:
            region = get_environment_variables()['env_region']
        config = botocore.config.Config(
            connect_timeout=1,
            read_timeout=1,
            retries={'max_attempts': 2},
            tcp_keepalive=True
        )
        client = boto3.client(service_name, region_name=region, config=config)
        GlobalCache.boto3_clients[key] = client
    return GlobalCache.boto3_clients[key]

def get_parameter_value(parameter_name: str) -> str:
    """Get parameter from SSM Parameter Store with caching"""
    if parameter_name in GlobalCache.ssm_parameters:
        return GlobalCache.ssm_parameters[parameter_name]
    
    try:
        ssm_client = get_boto3_client('ssm')
        response = ssm_client.get_parameter(Name=parameter_name)
        value = response['Parameter']['Value']
        GlobalCache.ssm_parameters[parameter_name] = value
        return value
    except Exception as e:
        logger.error(f"Failed to get parameter {parameter_name}: {str(e)}")
        raise

def get_secret_value(secret_arn: str) -> Dict[str, Any]:
    """Get secret from Secrets Manager with caching"""
    if secret_arn in GlobalCache.secrets:
        return GlobalCache.secrets[secret_arn]
    
    try:
        secrets_client = get_boto3_client('secretsmanager')
        response = secrets_client.get_secret_value(SecretId=secret_arn)
        secret = json.loads(response['SecretString'])
        GlobalCache.secrets[secret_arn] = secret
        return secret
    except Exception as e:
        logger.error(f"Failed to get secret {secret_arn}: {str(e)}")
        raise

def get_db_config() -> Dict[str, str]:
    """Get database configuration from AWS Parameter Store and Secrets Manager"""
    try:
        # Get environment variables
        env_vars = get_environment_variables()
        project_name = env_vars['project_name']
        stage = env_vars['stage']
        type = env_vars['type']
        
        # Get secret ARN from Parameter Store
        secret_manager_arn = get_parameter_value(f'/{project_name}/{stage}/{type}/cdk/rds_pgdb/secret_arn')
        
        # Get secret from Secrets Manager
        secret = get_secret_value(secret_manager_arn)
        
        # Get proxy endpoint from Parameter Store
        rds_pg_proxy_endpoint = get_parameter_value(f'/{project_name}/{stage}/{type}/cdk/rds_pgdb/proxy_endpoint')
        
        # Return database configuration
        return {
            'username'  : secret['username'],
            'password'  : secret['password'],
            'host'      : rds_pg_proxy_endpoint,
            'port'      : '5432',
            'database'  : secret['dbname']
        }
    except Exception as e:
        logger.error(f"Failed to get database configuration: {str(e)}")
        raise

def get_ssh_tunnel_config() -> Dict[str, str]:
    """Get SSH tunnel configuration for connecting to database"""
    try:
        # Get environment variables
        env_vars        = get_environment_variables()
        project_name    = env_vars['project_name']
        stage           = env_vars['stage']
        type            = env_vars['type']
        
        # Get SSH key filename
        ssh_key_filename = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_pem_file')
        
        # Get SSH host
        ssh_host = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name')
        
        # Get SSH username
        ssh_username = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username')
        
        # Get RDS proxy endpoint
        rds_pg_proxy_endpoint = get_parameter_value(f'/{project_name}/{stage}/{type}/cdk/rds_pgdb/proxy_endpoint')
        
        # Get directory path for SSH key
        dir_path = os.path.dirname(os.path.realpath(__file__))
        ssh_key_path = f"{dir_path}/{ssh_key_filename}.pem"
        if not os.path.exists(ssh_key_path):
            raise FileNotFoundError(f"SSH key file not found: {ssh_key_path}")
        
        # Return SSH tunnel configuration
        return {
            'ssh_host'      : ssh_host,
            'ssh_username'  : ssh_username,
            'ssh_key_path'  : ssh_key_path,
            'remote_host'   : rds_pg_proxy_endpoint,
            'remote_port'   : 5432,
            'local_port'    : 5433  # Use different port to avoid conflicts
        }
    except Exception as e:
        logger.error(f"Failed to get SSH tunnel configuration: {str(e)}")
        raise