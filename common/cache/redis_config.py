import logging
import asyncio
import os
from typing import Dict, Any, Optional

import redis.asyncio as redis
from sshtunnel import SSHTunnelForwarder

from common.db.config import get_environment_variables, get_parameter_value

# Set up logging
logger = logging.getLogger(__name__)

# Global Redis client and tunnel
class RedisCache:
    client: Optional[redis.Redis] = None
    ssh_tunnel = None
    
    # Redis connection configuration with TLS support
    REDIS_CONFIG = {
        'socket_timeout': 10,
        'socket_connect_timeout': 10,
        'retry_on_timeout': True,
        'health_check_interval': 30,
        'max_connections': 100,
        'ssl': True,  # Enable TLS/SSL for AWS ElastiCache
        'ssl_cert_reqs': None  # Don't verify certificate
    }

def get_redis_ssh_tunnel_config() -> Optional[Dict[str, str]]:
    """Get SSH tunnel configuration for connecting to Redis"""
    env_vars = get_environment_variables()
    
    # Only enable SSH tunnel if RUN_LOCAL is true
    if not env_vars.get('run_local', False):
        return None
    
    try:
        # Get environment variables
        project_name = env_vars['project_name']
        stage = env_vars['stage']
        type = env_vars['type']
        
        # Get SSH parameters from Parameter Store
        ssh_key_filename    = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_pem_file')
        ssh_host            = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name')
        ssh_username        = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username')
        
        # Get Redis endpoint
        redis_endpoint      = get_parameter_value(f'/{project_name}/{stage}/{type}/cdk/valkey/endpoint')
        
        # Find SSH key path
        dir_path = os.path.dirname(os.path.realpath(__file__))
        ssh_key_path = f"{dir_path}/{ssh_key_filename}.pem"
        if not os.path.exists(ssh_key_path):
            db_dir_path = os.path.dirname(os.path.dirname(os.path.realpath(__file__))) + "/db"
            ssh_key_path = f"{db_dir_path}/{ssh_key_filename}.pem"
            if not os.path.exists(ssh_key_path):
                raise FileNotFoundError(f"SSH key file not found in cache or db directory")
        
        # Return configuration
        return {
            'ssh_host': ssh_host,
            'ssh_username': ssh_username,
            'ssh_key_path': ssh_key_path,
            'remote_host': redis_endpoint.split(':')[0],
            'remote_port': 6379,  # Default Redis port
            'local_port': 6380  # Use different port to avoid conflicts
        }
    except Exception as e:
        logger.error(f"Failed to get SSH tunnel configuration for Redis: {str(e)}")
        return None

def setup_redis_ssh_tunnel() -> Optional[SSHTunnelForwarder]:
    """Set up SSH tunnel for Redis connection"""
    try:
        # Get SSH tunnel configuration
        ssh_config = get_redis_ssh_tunnel_config()
        if not ssh_config:
            return None
        
        # Set proper permissions for SSH key
        try:
            os.chmod(ssh_config["ssh_key_path"], 0o600)
        except Exception:
            pass
        
        # Create and start SSH tunnel
        tunnel = SSHTunnelForwarder(
            (ssh_config["ssh_host"], 22),
            ssh_username=ssh_config["ssh_username"],
            ssh_pkey=ssh_config["ssh_key_path"],
            remote_bind_address=(ssh_config["remote_host"], ssh_config["remote_port"]),
            local_bind_address=("127.0.0.1", int(ssh_config.get("local_port", 6380))),
            set_keepalive=10
        )
        
        tunnel.start()
        
        if tunnel.is_active:
            logger.info(f"Redis SSH tunnel established on port {tunnel.local_bind_port}")
            return tunnel
        else:
            logger.error("Redis SSH tunnel failed to start")
            return None
    except Exception as e:
        logger.error(f"Failed to set up Redis SSH tunnel: {str(e)}")
        return None

def get_redis_config() -> Dict[str, str]:
    """Get Redis configuration from AWS Parameter Store"""
    env_vars = get_environment_variables()
    
    try:
        # Get environment variables
        project_name = env_vars['project_name']
        stage = env_vars['stage']
        type = env_vars['type']
        
        # Get Redis endpoint from Parameter Store
        redis_endpoint = get_parameter_value(f'/{project_name}/{stage}/{type}/cdk/valkey/endpoint')
        
        # Use local tunnel if running locally
        run_local = env_vars.get('run_local', False)
        if run_local and RedisCache.ssh_tunnel and RedisCache.ssh_tunnel.is_active:
            host = "127.0.0.1"
            port = RedisCache.ssh_tunnel.local_bind_port
            logger.info(f"Using SSH tunnel for Redis connection on {host}:{port}")
        else:
            # Extract host and port from endpoint
            if ':' in redis_endpoint:
                host, port_str = redis_endpoint.rsplit(':', 1)
                port = int(port_str)
            else:
                host = redis_endpoint
                port = 6379
        
        # Return Redis configuration
        return {
            'host': host,
            'port': port,
            'db': 0,
            'decode_responses': True
        }
    except Exception as e:
        logger.error(f"Failed to get Redis configuration: {str(e)}")
        raise

async def get_redis_client() -> redis.Redis:
    """Get Redis client with connection pooling and TLS support"""
    if RedisCache.client is None:
        try:
            # Setup SSH tunnel if needed
            env_vars = get_environment_variables()
            if env_vars.get('run_local', False) and not RedisCache.ssh_tunnel:
                RedisCache.ssh_tunnel = setup_redis_ssh_tunnel()
                await asyncio.sleep(1)  # Wait for tunnel to establish
            
            # Get Redis configuration
            redis_config = get_redis_config()
            
            # Create Redis client with connection pooling and TLS
            RedisCache.client = redis.Redis(
                **redis_config,
                **RedisCache.REDIS_CONFIG
            )
            
            # Test connection
            try:
                await asyncio.wait_for(RedisCache.client.ping(), timeout=5.0)
                logger.info("Redis connection established successfully")
            except asyncio.TimeoutError:
                logger.warning("Redis ping timed out, but continuing with connection")
        except Exception as e:
            logger.error(f"Failed to establish Redis connection: {str(e)}")
            raise
    
    return RedisCache.client

async def close_redis_connection():
    """Close Redis connection and SSH tunnel"""
    if RedisCache.client:
        try:
            await RedisCache.client.close()
            RedisCache.client = None
        except Exception as e:
            logger.error(f"Error closing Redis connection: {str(e)}")
    
    if RedisCache.ssh_tunnel and RedisCache.ssh_tunnel.is_active:
        try:
            RedisCache.ssh_tunnel.stop()
            RedisCache.ssh_tunnel = None
        except Exception as e:
            logger.error(f"Error closing Redis SSH tunnel: {str(e)}")