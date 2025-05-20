from typing import Annotated
from fastapi import Depends
import redis.asyncio as redis

from common.cache.redis_session import get_redis_db

# Type alias for Redis dependency
RedisSession = Annotated[redis.Redis, Depends(get_redis_db)]