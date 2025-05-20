import logging
from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import Depends

from common.cache.redis_config import get_redis_client

# Set up logging
logger = logging.getLogger(__name__)

async def get_redis_db() -> redis.Redis:
    """Get Redis client for FastAPI dependency injection"""
    client = await get_redis_client()
    try:
        yield client
    except Exception as e:
        logger.error(f"Redis operation error: {str(e)}")
        # Don't close connection here as it's shared

@asynccontextmanager
async def get_redis_session():
    """
    Async context manager for Redis client access
    
    Example usage:
    async with get_redis_session() as redis_client:
        await redis_client.set("key", "value")
    """
    client = await get_redis_client()
    try:
        yield client
    except Exception as e:
        logger.error(f"Redis operation failed: {str(e)}")
        raise