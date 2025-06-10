# app/db/config.py
import os
import json
import logging
import tempfile
import platform
import hashlib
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
    ssh_key_files: Dict[str, str] = {}  # Cache for SSH key temp files
    
    # Optimized database pool configuration for RDS Proxy
    DB_POOL_CONFIG = {
        'pool_size': 100,          
        'max_overflow': 50,       
        'pool_timeout': 10,       
        'pool_recycle': 180,      
        'pool_pre_ping': True,    
        'pool_use_lifo': True,    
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

def get_parameter_value(parameter_name: str, with_decryption: bool = False) -> str:
    """Get parameter from SSM Parameter Store with caching"""
    cache_key = f"{parameter_name}_{with_decryption}"
    if cache_key in GlobalCache.ssm_parameters:
        return GlobalCache.ssm_parameters[cache_key]
    
    try:
        ssm_client = get_boto3_client('ssm')
        response = ssm_client.get_parameter(Name=parameter_name, WithDecryption=with_decryption)
        value = response['Parameter']['Value']
        GlobalCache.ssm_parameters[cache_key] = value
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
    Uses caching to avoid recreating temp files on every call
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
        
        # Create cache key for this SSH configuration
        cache_key = f"{project_name}_{stage}_{type}"
        
        # Check if we already have a cached SSH key file
        if cache_key in GlobalCache.ssh_key_files:
            cached_key_path = GlobalCache.ssh_key_files[cache_key]
            if os.path.exists(cached_key_path):
                logger.debug(f"Using cached SSH key file: {cached_key_path}")
                
                # Still need to get other parameters (these are cached in get_parameter_value)
                ssh_host = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name')
                ssh_username = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username')
                rds_pg_proxy_endpoint = get_parameter_value(f'/{project_name}/{stage}/{type}/cdk/rds_pgdb/proxy_endpoint')
                
                return {
                    'ssh_host': ssh_host,
                    'ssh_username': ssh_username,
                    'ssh_key_path': cached_key_path,
                    'remote_host': rds_pg_proxy_endpoint,
                    'remote_port': 5432,
                    'local_port': 5435,
                    'temp_key_file': True,
                    'cached': True
                }
        
        # Get SSH key ID from Parameter Store (cached)
        ssh_key_id = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_key_id')
        
        # Get SSH key contents from Parameter Store (cached)
        ssh_key_contents = get_parameter_value(f'/ec2/keypair/{ssh_key_id}', with_decryption=True)
        
        # Get other parameters (cached)
        ssh_host = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name')
        ssh_username = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username')
        rds_pg_proxy_endpoint = get_parameter_value(f'/{project_name}/{stage}/{type}/cdk/rds_pgdb/proxy_endpoint')
        
        # Create temporary file for SSH key (only if not cached)
        temp_key_file = tempfile.NamedTemporaryFile(mode='w', suffix='.pem', delete=False)
        temp_key_file.write(ssh_key_contents)
        temp_key_file.close()
        
        # Set proper permissions for SSH key file (cross-platform)
        try:
            if platform.system() != 'Windows':
                # Unix-like systems (Mac, Linux)
                os.chmod(temp_key_file.name, 0o600)
            else:
                # Windows - use different approach
                import stat
                os.chmod(temp_key_file.name, stat.S_IREAD | stat.S_IWRITE)
        except Exception as e:
            logger.warning(f"Could not set file permissions: {e}")
        
        # Cache the SSH key file path
        GlobalCache.ssh_key_files[cache_key] = temp_key_file.name
        logger.debug(f"Created and cached SSH key file: {temp_key_file.name}")
        
        # Return SSH tunnel configuration
        return {
            'ssh_host': ssh_host,
            'ssh_username': ssh_username,
            'ssh_key_path': temp_key_file.name,
            'remote_host': rds_pg_proxy_endpoint,
            'remote_port': 5432,
            'local_port': 5435,
            'temp_key_file': True,
            'cached': False  # Indicates this was just created
        }
    except Exception as e:
        logger.error(f"Failed to get SSH tunnel configuration: {str(e)}")
        raise

def cleanup_all_ssh_key_files() -> None:
    """Clean up all cached SSH key files - call this on application shutdown"""
    for cache_key, key_path in GlobalCache.ssh_key_files.items():
        try:
            if os.path.exists(key_path):
                os.unlink(key_path)
                logger.info(f"Cleaned up SSH key file for {cache_key}: {key_path}")
        except Exception as e:
            logger.warning(f"Failed to clean up SSH key file {key_path}: {e}")
    GlobalCache.ssh_key_files.clear()