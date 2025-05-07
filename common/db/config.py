# app/db/config.py
import os
import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path

# Set up logging
logger = logging.getLogger(__name__)

# Import settings from config_settings
try:
    from common.utils.config_settings import get_settings
except ImportError:
    logger.warning("Could not import settings from config_setings")

import boto3
import botocore

# Global cache for parameters and secrets
class GlobalCache:
    ssm_parameters: Dict[str, str] = {}
    secrets: Dict[str, Dict[str, Any]] = {}
    boto3_clients: Dict[str, Any] = {}
    
    # Optimized database pool configuration for RDS Proxy
    DB_POOL_CONFIG = {
        'pool_size': 100,           # Reduced from 15 to prevent connection exhaustion
        'max_overflow': 50,         # Reduced from 5 to prevent connection spikes
        'pool_timeout': 10,        # Increased from 5 to allow more time to get a connection
        'pool_recycle': 180,       # Reduced from 1800 (5 minutes instead of 30) to work better with RDS Proxy
        'pool_pre_ping': True,     # Keep for health checks
        'pool_use_lifo': True,      # Better for connection reuse
        'future': True 
    }

def get_environment_variables() -> Dict[str, Any]:
    """
    Get environment variables, preferring settings object if available
    """
    if get_settings:
        try:
            settings = get_settings()
            return {
                'env_region': settings.ENV_REGION,
                'project_name': settings.PROJECT_NAME,
                'stage': settings.STAGE,
                'type': settings.TYPE,
                'run_local': settings.RUN_LOCAL
            }
        except Exception as e:
            logger.warning(f"Failed to get settings from config_setting: {e}")
    
    else:
        logger.warning("Settings object not available")

    return

def get_boto3_client(service_name: str, region: Optional[str] = None) -> Any:
    """Get cached boto3 client"""
    key = f"{service_name}_{region or 'default'}"
    if key not in GlobalCache.boto3_clients:
        if region is None:
            region = get_environment_variables()['env_region']
        
        # Optimized boto3 client configuration for better performance
        config = botocore.config.Config(
            connect_timeout=2,      # Slightly increased for reliability
            read_timeout=2,         # Slightly increased for reliability
            retries={'max_attempts': 3, 'mode': 'standard'}, # Improved retry strategy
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
    """
    Get database configuration from AWS Parameter Store and Secrets Manager
    or local configuration for development
    """
    env_vars = get_environment_variables()
            
    try:
        # Regular AWS-based configuration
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
            'username': secret['username'],
            'password': secret['password'],
            'host': rds_pg_proxy_endpoint,
            'port': '5432',
            'database': secret['dbname']
        }
    except Exception as e:
        logger.error(f"Failed to get database configuration: {str(e)}")
        raise

def get_ssh_tunnel_config() -> Dict[str, str]:
    """
    Get SSH tunnel configuration for connecting to database
    """
    env_vars = get_environment_variables()
    
    # Only enable SSH tunnel if RUN_LOCAL is true
    if not env_vars.get('run_local', False):
        logger.info("SSH tunnel disabled - not running locally")
        return None
    
    try:
        # Get environment variables
        project_name = env_vars['project_name']
        stage = env_vars['stage']
        type = env_vars['type']
        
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
            'ssh_host': ssh_host,
            'ssh_username': ssh_username,
            'ssh_key_path': ssh_key_path,
            'remote_host': rds_pg_proxy_endpoint,
            'remote_port': 5432,
            'local_port': 5435  # Use different port to avoid conflicts
        }
    except Exception as e:
        logger.error(f"Failed to get SSH tunnel configuration: {str(e)}")
        raise