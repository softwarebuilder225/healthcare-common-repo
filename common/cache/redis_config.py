import logging
import asyncio
import os
import tempfile
import platform
from typing import Dict, Any, Optional

import redis.asyncio as redis
from sshtunnel import SSHTunnelForwarder

from common.db.config import get_environment_variables, get_parameter_value

# Set up logging
logger = logging.getLogger(__name__)

# Global Redis client and tunnel with SSH key caching
class RedisCache:
    client: Optional[redis.Redis] = None
    ssh_tunnel = None
    ssh_key_files: Dict[str, str] = {}  # Cache for SSH key temp files
    
    # Redis connection configuration with TLS support and improved timeouts for large data
    REDIS_CONFIG = {
        'socket_timeout': 60,  # Increased from 10 to 60 seconds for large data operations
        'socket_connect_timeout': 30,  # Increased from 10 to 30 seconds
        'retry_on_timeout': True,
        'health_check_interval': 30,
        'max_connections': 100,
        'ssl': True,  # Enable TLS/SSL for AWS ElastiCache
        'ssl_cert_reqs': None  # Don't verify certificate
    }

def get_redis_ssh_tunnel_config(valkey_id: str = "1") -> Optional[Dict[str, str]]:
    """Get SSH tunnel configuration for connecting to Redis"""
    env_vars = get_environment_variables()
    
    # Only enable SSH tunnel if RUN_LOCAL is true
    if not env_vars.get('run_local', False):
        return None
    
    try:
        # Get environment variables
        project_name = env_vars['project_name']
        stage = env_vars['stage']
        
        # Create cache key for this SSH configuration
        cache_key = f"redis_{project_name}_{stage}_{valkey_id}"
        
        # Check if we already have a cached SSH key file
        if cache_key in RedisCache.ssh_key_files:
            cached_key_path = RedisCache.ssh_key_files[cache_key]
            if os.path.exists(cached_key_path):
                logger.debug(f"Using cached SSH key file for Redis: {cached_key_path}")
                
                # Still need to get other parameters (these are cached in get_parameter_value)
                ssh_host = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_public_dns_name')
                ssh_username = get_parameter_value(f'/{project_name}/{stage}/cdk/kitsa_pre_cicd_infra/bastion_ec2_username')
                redis_endpoint = get_parameter_value(f'/{project_name}/{stage}/{valkey_id}/cdk/valkey/endpoint')
                
                return {
                    'ssh_host': ssh_host,
                    'ssh_username': ssh_username,
                    'ssh_key_path': cached_key_path,
                    'remote_host': redis_endpoint.split(':')[0],
                    'remote_port': 6379,  # Default Redis port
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
        redis_endpoint = get_parameter_value(f'/{project_name}/{stage}/{valkey_id}/cdk/valkey/endpoint')
        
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
            logger.warning(f"Could not set file permissions for Redis SSH key: {e}")
        
        # Cache the SSH key file path
        RedisCache.ssh_key_files[cache_key] = temp_key_file.name
        logger.debug(f"Created and cached SSH key file for Redis: {temp_key_file.name}")
        
        # Return configuration
        return {
            'ssh_host': ssh_host,
            'ssh_username': ssh_username,
            'ssh_key_path': temp_key_file.name,
            'remote_host': redis_endpoint.split(':')[0],
            'remote_port': 6379,  # Default Redis port
            'temp_key_file': True,
            'cached': False  # Indicates this was just created
        }
    except Exception as e:
        logger.error(f"Failed to get SSH tunnel configuration for Redis: {str(e)}")
        return None

def setup_redis_ssh_tunnel(valkey_id: str = "1") -> Optional[SSHTunnelForwarder]:
    """Set up SSH tunnel for Redis connection"""
    try:
        # Get SSH tunnel configuration
        ssh_config = get_redis_ssh_tunnel_config(valkey_id=valkey_id)
        if not ssh_config:
            return None
        
        # Create and start SSH tunnel
        tunnel = SSHTunnelForwarder(
            (ssh_config["ssh_host"], 22),
            ssh_username=ssh_config["ssh_username"],
            ssh_pkey=ssh_config["ssh_key_path"],
            remote_bind_address=(ssh_config["remote_host"], ssh_config["remote_port"]),
            local_bind_address=("127.0.0.1", 0),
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

def get_redis_config(valkey_id: str = "1") -> Dict[str, str]:
    """Get Redis configuration from AWS Parameter Store"""
    env_vars = get_environment_variables()
    
    try:
        # Get environment variables
        project_name = env_vars['project_name']
        stage = env_vars['stage']
        
        # Get Redis endpoint from Parameter Store
        redis_endpoint = get_parameter_value(f'/{project_name}/{stage}/{valkey_id}/cdk/valkey/endpoint')
        
        # Use local tunnel if running locally
        run_local = env_vars.get('run_local', False)
        if run_local and RedisCache.ssh_tunnel and RedisCache.ssh_tunnel.is_active:
            host = "127.0.0.1"
            port = RedisCache.ssh_tunnel.local_bind_port
            logger.info(f"Using SSH tunnel for Redis connection on {host}:{port} (Valkey ID={valkey_id}, endpoint={redis_endpoint})")
        else:
            # Extract host and port from endpoint
            if ':' in redis_endpoint:
                host, port_str = redis_endpoint.rsplit(':', 1)
                port = int(port_str)
            else:
                host = redis_endpoint
                port = 6379
            logger.info(f"Connecting directly to Redis on {host}:{port} (Valkey ID={valkey_id})")
        
        # Return Redis configuration
        return {
            'host': host,
            'port': port,
            'db': 0,
            'decode_responses': False  # Changed to False to support binary data (gzip)
        }
    except Exception as e:
        logger.error(f"Failed to get Redis configuration: {str(e)}")
        raise

async def get_redis_client(valkey_id: str = "1") -> redis.Redis:
    """Get Redis client with connection pooling and TLS support"""
    if RedisCache.client is None:
        try:
            # Setup SSH tunnel if needed
            env_vars = get_environment_variables()
            if env_vars.get('run_local', False) and not RedisCache.ssh_tunnel:
                RedisCache.ssh_tunnel = setup_redis_ssh_tunnel(valkey_id=valkey_id)
                await asyncio.sleep(1)  # Wait for tunnel to establish
            
            # Get Redis configuration
            redis_config = get_redis_config(valkey_id=valkey_id)
            
            # Create Redis client with connection pooling and TLS
            RedisCache.client = redis.Redis(
                **redis_config,
                **RedisCache.REDIS_CONFIG
            )
            
            # Test connection
            try:
                await asyncio.wait_for(RedisCache.client.ping(), timeout=5.0)
                logger.info(f"Redis connection established successfully (Valkey ID={valkey_id}, host={redis_config['host']}:{redis_config['port']})")
            except asyncio.TimeoutError:
                logger.warning(f"Redis ping timed out, but continuing with connection (Valkey ID={valkey_id}, host={redis_config['host']}:{redis_config['port']})")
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

def cleanup_redis_ssh_key_files() -> None:
    """Clean up all cached SSH key files for Redis - call this on application shutdown"""
    for cache_key, key_path in RedisCache.ssh_key_files.items():
        try:
            if os.path.exists(key_path):
                os.unlink(key_path)
                logger.info(f"Cleaned up Redis SSH key file for {cache_key}: {key_path}")
        except Exception as e:
            logger.warning(f"Failed to clean up Redis SSH key file {key_path}: {e}")
    RedisCache.ssh_key_files.clear()