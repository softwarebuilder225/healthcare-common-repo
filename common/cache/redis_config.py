import logging
import asyncio
from typing import Dict, Any, Optional

import redis.asyncio as redis

from common.db.config import get_environment_variables, get_parameter_value
from common.utils.config_settings import get_settings

# Set up logging
logger = logging.getLogger(__name__)

# Global Redis client
class RedisCache:
    client: Optional[redis.Redis] = None

    # Redis connection configuration with TLS support
    REDIS_CONFIG = {
        'socket_timeout': 60,
        'socket_connect_timeout': 30,
        'retry_on_timeout': True,
        'health_check_interval': 30,
        'max_connections': 100,
        'ssl': True,          # AWS Valkey requires TLS end-to-end (even via SSM tunnel)
        'ssl_cert_reqs': None  # Don't verify certificate
    }

def get_redis_config(valkey_id: str = "1") -> Dict[str, Any]:
    """Get Redis host/port configuration.

    Local (RUN_LOCAL=True): connects to the localhost port opened by connect.sh.
    Production/staging: fetches the Valkey endpoint from SSM Parameter Store.
    AWS Valkey requires TLS end-to-end in both cases.
    """
    settings = get_settings()
    env_vars = get_environment_variables()

    try:
        if settings.RUN_LOCAL:
            host = "127.0.0.1"
            port = settings.LOCAL_VALKEY_PORT
            logger.info(f"Using local SSM tunnel for Redis on {host}:{port} (Valkey ID={valkey_id})")
            return {'host': host, 'port': port, 'db': 0, 'decode_responses': False}

        # Production/staging: resolve endpoint from Parameter Store
        project_name = env_vars['project_name']
        stage = env_vars['stage']
        redis_endpoint = get_parameter_value(f'/{project_name}/{stage}/{valkey_id}/cdk/valkey/endpoint')

        if ':' in redis_endpoint:
            host, port_str = redis_endpoint.rsplit(':', 1)
            port = int(port_str)
        else:
            host = redis_endpoint
            port = 6379

        logger.info(f"Connecting to Redis on {host}:{port} (Valkey ID={valkey_id})")
        return {'host': host, 'port': port, 'db': 0, 'decode_responses': False}
    except Exception as e:
        logger.error(f"Failed to get Redis configuration: {str(e)}")
        raise


async def get_redis_client(valkey_id: str = "1") -> redis.Redis:
    """Get Redis client with connection pooling and TLS support."""
    if RedisCache.client is None:
        try:
            redis_config = get_redis_config(valkey_id=valkey_id)

            RedisCache.client = redis.Redis(
                **redis_config,
                **RedisCache.REDIS_CONFIG,
            )

            try:
                await asyncio.wait_for(RedisCache.client.ping(), timeout=5.0)
                logger.info(f"Redis connection established (Valkey ID={valkey_id}, host={redis_config['host']}:{redis_config['port']})")
            except asyncio.TimeoutError:
                logger.warning(f"Redis ping timed out, but continuing (Valkey ID={valkey_id}, host={redis_config['host']}:{redis_config['port']})")
        except Exception as e:
            logger.error(f"Failed to establish Redis connection: {str(e)}")
            raise

    return RedisCache.client

async def close_redis_connection():
    """Close Redis connection."""
    if RedisCache.client:
        try:
            await RedisCache.client.close()
            RedisCache.client = None
        except Exception as e:
            logger.error(f"Error closing Redis connection: {str(e)}")