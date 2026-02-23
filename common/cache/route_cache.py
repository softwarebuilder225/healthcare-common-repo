"""
General-purpose Redis caching decorator for FastAPI routes.

SUPER SIMPLE USAGE:
    @router.get("/endpoint")
    @with_cache(key="my_endpoint")
    async def my_endpoint(db: DBSession, param1: str):
        return StandardResponse(status="success", data=result)

That's it! Caching is automatic with:
- ✅ 24 hour default TTL
- ✅ Only caches successful responses
- ✅ Background cache updates (non-blocking)
- ✅ Smart cache key generation from parameters

Requirements:
- Handler MUST return StandardResponse with .status attribute
- No redis parameter needed - decorator handles it automatically
"""

import asyncio
import hashlib
import json
import logging
from functools import wraps
from typing import Any, Callable, Optional, List
from fastapi import Response
from datetime import datetime

from common.cache.redis_config import get_redis_client
from common.models.api_models import ResponseStatus

logger = logging.getLogger(__name__)


def _generate_cache_key(key: str, invalidation_keys: List[str], **kwargs) -> str:
    """
    Generate a deterministic cache key from function parameters.
    
    Args:
        key: Cache key identifier (e.g., "site_trials", "org_details")
        invalidation_keys: List of parameter names to extract for invalidation (e.g., ["profile_id"])
        **kwargs: All function parameters (excluding db, redis, user_context, request, response)
    
    Returns:
        A unique cache key string in format: {key}:{inv_key1=val1}:{inv_key2=val2}:hash={param_hash}
        Example: site_detail/trials:profile_id=mayo-clinic:hash=a1b2c3d4e5f6
    """
    # Filter out common FastAPI dependencies that shouldn't affect cache
    excluded_params = {'db', 'redis', 'user_context', 'request', 'response', 'background_tasks'}
    
    # Extract invalidation key values
    inv_parts = []
    for inv_key in invalidation_keys:
        if inv_key in kwargs and inv_key not in excluded_params:
            inv_value = kwargs[inv_key]
            # Convert to string for cache key
            inv_parts.append(f"{inv_key}={inv_value}")
        elif inv_key == "user_id" and "user_context" in kwargs:
            # Special handling: extract user_id from user_context if it's a dict-like object
            user_context = kwargs.get("user_context")
            if user_context and isinstance(user_context, dict) and "user_id" in user_context:
                inv_value = user_context["user_id"]
                inv_parts.append(f"{inv_key}={inv_value}")
    
    # Build cache params (excluding invalidation keys since they're already in the key)
    cache_params = {
        k: v for k, v in kwargs.items() 
        if k not in excluded_params and k not in invalidation_keys
    }
    
    # Sort parameters for consistent key generation
    params_str = json.dumps(cache_params, sort_keys=True, default=str)
    
    # Create hash for long parameter strings
    params_hash = hashlib.md5(params_str.encode()).hexdigest()[:12]
    
    # Build final cache key (without "cache:" prefix for easier Redis browsing)
    if inv_parts:
        return f"{key}:{':'.join(inv_parts)}:hash={params_hash}"
    else:
        return f"{key}:hash={params_hash}"


def _serialize_response(data: Any) -> str:
    """Serialize response data for Redis storage"""
    if isinstance(data, Response):
        # Can't cache raw Response objects
        return None
    
    try:
        # Handle Pydantic models
        if hasattr(data, 'model_dump'):
            data = data.model_dump()
        elif hasattr(data, 'dict'):
            data = data.dict()
        
        return json.dumps(data, default=str)
    except Exception as e:
        logger.warning(f"Failed to serialize response for caching: {e}")
        return None


def _deserialize_response(cached_str: str) -> Any:
    """Deserialize cached response data"""
    try:
        return json.loads(cached_str)
    except Exception as e:
        logger.warning(f"Failed to deserialize cached response: {e}")
        return None


async def _get_from_cache(redis, cache_key: str) -> Optional[Any]:
    """Get data from Redis cache"""
    try:
        cached_data = await redis.get(cache_key)
        if cached_data:
            # Handle bytes response
            if isinstance(cached_data, bytes):
                cached_data = cached_data.decode('utf-8')
            
            logger.info(f"Cache HIT: {cache_key}")
            return _deserialize_response(cached_data)
        else:
            logger.info(f"Cache MISS: {cache_key}")
            return None
    except Exception as e:
        logger.warning(f"Redis get error for {cache_key}: {e}")
        return None


async def _set_to_cache(redis, cache_key: str, data: Any, ttl: int):
    """Set data to Redis cache with TTL"""
    try:
        serialized = _serialize_response(data)
        if serialized:
            await redis.setex(cache_key, ttl, serialized.encode('utf-8'))
            logger.info(f"Cached data for {cache_key} (TTL: {ttl}s)")
    except Exception as e:
        logger.warning(f"Redis set error for {cache_key}: {e}")


async def _invalidate_cache(redis, cache_keys: List[str]):
    """Invalidate cache keys - deletes one at a time to handle Redis Cluster slot distribution"""
    if not cache_keys:
        return
    
    deleted_count = 0
    for key in cache_keys:
        try:
            deleted = await redis.delete(key)
            deleted_count += deleted
        except Exception as e:
            logger.warning(f"Redis delete error for key {key}: {e}")
    
    if deleted_count > 0:
        logger.info(f"Invalidated {deleted_count} cache keys")


async def _invalidate_by_patterns(redis, keys: List[str], inv_strings: List[str]) -> int:
    """
    Core invalidation logic: for each cache key and invalidation string combination,
    find and delete matching Redis keys using pattern matching.
    
    Args:
        redis: Redis client
        keys: List of cache key identifiers (e.g., ["site_detail/info", "site_detail/simplified"])
        inv_strings: List of invalidation strings (e.g., ["profile_id=abc123", "profile_id=xyz789"])
                    Each inv_string represents entity identifiers for cache invalidation.
    
    Returns:
        Total number of cache keys deleted
    
    Example:
        # Single invalidation string
        await _invalidate_by_patterns(redis, ["site_detail/info"], ["profile_id=abc123"])
        # Creates pattern: site_detail/info:profile_id=abc123:*
        
        # Multiple invalidation strings (e.g., for list of entities)
        await _invalidate_by_patterns(redis, ["profile/org/sites"], ["profile_id=123", "profile_id=456"])
        # Creates patterns: profile/org/sites:profile_id=123:*, profile/org/sites:profile_id=456:*
    """
    total_deleted = 0
    
    for key in keys:
        for inv_str in inv_strings:
            pattern = f"{key}:{inv_str}:*"
            
            # Use SCAN to find matching keys
            keys_to_delete = []
            async for cache_key in redis.scan_iter(match=pattern):
                keys_to_delete.append(cache_key)
            
            if keys_to_delete:
                await _invalidate_cache(redis, keys_to_delete)
                total_deleted += len(keys_to_delete)
                logger.info(f"Invalidated {len(keys_to_delete)} keys matching pattern: {pattern}")
    
    return total_deleted


def with_cache(
    key: str,
    invalidation_keys: List[str],
    ttl: int = 86400,  # 24 hours default
    enabled: bool = True
):
    """
    Decorator for adding Redis caching to FastAPI route handlers.
    
    USAGE - Specify cache key and invalidation keprofile_id: str, ...):
            return StandardResponse(status="success", ...)
    
    Args:
        key: Cache key identifier (required) - e.g., "site_trials", "org_details"
        invalidation_keys: List of parameter names for cache invalidation (required)
                          - e.g., ["profile_id"], ["user_id"], ["org_id"]
                          - Use [] for endpoints with no specific invalidation needs
        ttl: Time to live in seconds (default: 24 hours = 86400s)
        enabled: Whether caching is enabled (default: True)
    
    Requirements:
        - Handler MUST return StandardResponse(status=ResponseStatus.SUCCESS, ...) object
        - Will raise TypeError if handler returns anything other than StandardResponse
        - Only responses with status="success" will be cached
        - invalidation_keys parameters MUST exist in function signature
    
    Example:
        @router.get("/sites/detail/trials")
        @with_cache(key="site_trials", invalidation_keys=["profile_id"])
        async def get_site_trials(
            db: DBSession,
            profile_id: str,
            page: int = 0
        ):
            return StandardResponse(
                status=ResponseStatus.SUCCESS,
                message="Success",
                data={...}
            )
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get Redis client directly
            try:
                redis = await get_redis_client()
            except Exception as e:
                logger.warning(f"Failed to get Redis client: {e}. Caching disabled for this request.")
                redis = None
            
            # If caching is disabled or no redis available, just call the handler
            if not enabled or not redis:
                return await func(*args, **kwargs)
            
            # Generate cache key
            cache_key = _generate_cache_key(key, invalidation_keys, **kwargs)
            
            # Try to get from cache
            cached_result = await _get_from_cache(redis, cache_key)
            
            if cached_result is not None:
                # Reconstruct StandardResponse from cached dict
                return cached_result
            
            # Execute the handler
            result = await func(*args, **kwargs)
            
            # Strict validation: must be StandardResponse with status attribute
            if not hasattr(result, 'status'):
                error_msg = (
                    f"CACHE ERROR in '{func.__name__}': Handler must return StandardResponse with 'status' attribute. "
                    f"Got {type(result).__name__}. "
                    f"Expected: StandardResponse(status=ResponseStatus.SUCCESS, ...). "
                    f"Caching is DISABLED for this route."
                )
                logger.error(error_msg)
                raise TypeError(error_msg)
            
            # Only cache successful responses
            status = result.status
            status_value = status.value if hasattr(status, 'value') else str(status)
            should_cache = status_value == "success"
            
            # Cache the result in background (non-blocking) if successful
            if should_cache:
                asyncio.create_task(_set_to_cache(redis, cache_key, result, ttl))
            
            return result
        
        return wrapper
    return decorator


def with_cache_invalidation(
    keys: List[str],
    invalidation_keys: List[str],
    enabled: bool = True
):
    """
    Decorator for invalidating cache after mutation operations (POST/PUT/DELETE).
    
    Uses the SAME parameters as @with_cache foprofile_id: str, ...):
            return StandardResponse(status="success", ...)
    
    Args:
        keys: List of cache key identifiers to invalidate (e.g., ["site_trials", "site_qa"])
        invalidation_keys: List of parameter names to extract values from (e.g., ["profile_id"])
        enabled: Whether cache invalidation is enabled (default: True)
    
    Example:
        # Invalidate trials cache for specific profile_id
        @router.post("/sites/trials/update")
        @with_cache_invalidation(keys=["site_trials"], invalidation_keys=["profile_id"])
        async def update_trial(
            db: DBSession,
            profile_id: str,  # This value is extracted
            data: TrialUpdate
        ):
            # Handler logic executes first
            result = update_trial_in_db(data)
            # Cache invalidation happens in background after return
            # Pattern: cache:site_trials:profile_id=mayo-clinic:*
            return result
        
        # Invalidate multiple cache types for specific profile_id
        @router.put("/sites/contact/update")
        @with_cache_invalidation(
            keys=["site_detail_info", "site_simplified_detail"],
            invalidation_keys=["profile_id"]
        )
        async def update_contact(db: DBSession, profile_id: str, ...):
            return StandardResponse(status="success", ...)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Execute the handler first
            result = await func(*args, **kwargs)
            
            # Invalidate cache in background (non-blocking)
            if enabled:
                try:
                    redis = await get_redis_client()
                except Exception as e:
                    logger.warning(f"Failed to get Redis client for cache invalidation: {e}")
                    redis = None
                
                if redis:
                    async def invalidate():
                        try:
                            # Extract invalidation key values from kwargs
                            excluded_params = {'db', 'redis', 'user_context', 'request', 'response', 'background_tasks'}
                            inv_values = {}
                            
                            for inv_key in invalidation_keys:
                                if inv_key in kwargs and inv_key not in excluded_params:
                                    inv_values[inv_key] = kwargs[inv_key]
                                else:
                                    # Search for the key inside Pydantic BaseModel objects in kwargs
                                    for param_name, param_value in kwargs.items():
                                        if param_name in excluded_params:
                                            continue
                                        # Check if it's a Pydantic model (has model_dump or __fields__)
                                        if hasattr(param_value, 'model_dump') or hasattr(param_value, '__fields__'):
                                            # Try attribute access for Pydantic models
                                            if hasattr(param_value, inv_key):
                                                inv_value = getattr(param_value, inv_key)
                                                if inv_value is not None:
                                                    inv_values[inv_key] = inv_value
                                                    break
                            
                            # Build invalidation key part (e.g., "profile_id=mayo-clinic")
                            inv_parts = [f"{k}={v}" for k, v in inv_values.items()]
                            inv_str = ":".join(inv_parts) if inv_parts else ""
                            
                            # Safety check: if invalidation keys were specified but not found, skip invalidation
                            if invalidation_keys and not inv_values:
                                logger.warning(
                                    f"Cache invalidation skipped: Could not extract invalidation keys {invalidation_keys} "
                                    f"from request parameters. This prevents accidentally clearing all caches."
                                )
                                return
                            
                            # Use shared invalidation logic
                            inv_strings = [inv_str] if inv_str else [""]
                            await _invalidate_by_patterns(redis, keys, inv_strings)
                        except Exception as e:
                            logger.warning(f"Cache invalidation error: {e}")
                    
                    # Await invalidation to ensure it completes before returning
                    # This prevents race conditions where the next request gets stale cached data
                    await invalidate()
            
            return result
        
        return wrapper
    return decorator


async def invalidate_cache_for_entities(
    keys: List[str],
    invalidation_params: dict,
    redis = None
):
    """
    Helper function to invalidate cache for multiple entity values.
    Handles cases where invalidation parameters contain lists (e.g., multiple org_ids).
    
    Args:
        keys: List of cache key identifiers to invalidate (e.g., ["site_list/table"])
        invalidation_params: Dict of parameter names to values. Values can be single values or lists.
                           Example: {"org_id": [1, 2, 3]} or {"profile_id": "abc123"}
        redis: Optional Redis client. If None, will get one from connection pool.
    
    Example usage:
        # Invalidate site list cache for multiple organizations
        await invalidate_cache_for_entities(
            keys=["site_list/table", "profile/org/managed_sites"],
            invalidation_params={"org_id": [1, 2, 3]},
            redis=redis
        )
        
        # Invalidate with mixed single and list values
        await invalidate_cache_for_entities(
            keys=["site_detail/info"],
            invalidation_params={"profile_id": "abc123"},
            redis=redis
        )
    """
    # Get redis client if not provided
    if redis is None:
        try:
            redis = await get_redis_client()
        except Exception as e:
            logger.warning(f"Failed to get Redis client for cache invalidation: {e}")
            return
    
    if not redis:
        return
    
    try:
        # Expand invalidation params into list of value combinations
        # If any param has a list value, we need to create separate patterns for each value
        param_combinations = []
        
        # Convert all values to lists for uniform processing
        params_as_lists = {}
        for param_name, param_value in invalidation_params.items():
            if isinstance(param_value, list):
                params_as_lists[param_name] = param_value
            else:
                params_as_lists[param_name] = [param_value]
        
        # If we have list values, create a pattern for each value
        # For now, assuming single-level expansion (all params have single values or one param has list)
        max_length = max(len(v) for v in params_as_lists.values())
        
        if max_length == 1:
            # Simple case: all single values
            inv_parts = [f"{k}={v[0]}" for k, v in params_as_lists.items()]
            param_combinations.append(":".join(inv_parts))
        else:
            # Complex case: at least one list value
            # Expand lists into separate patterns
            for param_name, param_values in params_as_lists.items():
                if len(param_values) > 1:
                    # This is the list param - create pattern for each value
                    for value in param_values:
                        inv_str = f"{param_name}={value}"
                        param_combinations.append(inv_str)
                    break  # Handle one list param for now
            else:
                # Fallback: create single pattern
                inv_parts = [f"{k}={v[0]}" for k, v in params_as_lists.items()]
                param_combinations.append(":".join(inv_parts))
        
        # Use shared invalidation logic
        total_deleted = await _invalidate_by_patterns(redis, keys, param_combinations)
        
        if total_deleted > 0:
            logger.info(f"Total cache invalidation: {total_deleted} keys across {len(keys)} cache types")
    
    except Exception as e:
        logger.warning(f"Cache invalidation error in helper function: {e}")


async def add_cache_for_entities(
    key: str,
    invalidation_keys: List[str],
    data: Any,
    ttl: int = 86400,
    redis = None,
    **kwargs
):
    """
    Helper function to manually add cache for specific entities.
    Uses the EXACT same key generation logic as @with_cache decorator.
    
    Args:
        key: Cache key identifier (e.g., "profile/org/managed_sites")
        invalidation_keys: List of param names that are entity identifiers (e.g., ["active_org_id"])
        data: Data to cache (should be StandardResponse or dict)
        ttl: Time to live in seconds (default: 24 hours = 86400s)
        redis: Optional Redis client. If None, will get one from connection pool.
        **kwargs: All function parameters (typically pass locals() to capture everything)
    
    Example usage:
        # Just pass locals() to capture all parameters automatically!
        await add_cache_for_entities(
            key="profile/org/managed_sites",
            invalidation_keys=["active_org_id"],
            data=result,
            ttl=1800,  # 30 minutes
            **locals()  # Automatically captures all function parameters
        )
        
        # Or for specific profile
        await add_cache_for_entities(
            key="site_detail/info",
            invalidation_keys=["profile_id"],
            data=site_data,
            **locals()
        )
    """
    # Get redis client if not provided
    if redis is None:
        try:
            redis = await get_redis_client()
        except Exception as e:
            logger.warning(f"Failed to get Redis client for cache creation: {e}")
            return
    
    if not redis:
        return
    
    try:
        # Use the EXACT same cache key generation logic as the decorator
        cache_key = _generate_cache_key(key, invalidation_keys, **kwargs)
        
        # Use the same caching logic as the decorator
        await _set_to_cache(redis, cache_key, data, ttl)
        
        logger.info(f"Manually cached data for key: {cache_key}")
    
    except Exception as e:
        logger.warning(f"Manual cache creation error: {e}")


def with_redirect_cache(
    key: str,
    invalidation_keys: List[str],
    ttl: int = 432000,  # 5 days default
    enabled: bool = True
):
    """
    Specialized cache decorator for FastAPI RedirectResponse endpoints.
    
    Caches the redirect URL rather than the full Response object, allowing
    efficient caching of QR code redirects and similar redirect endpoints.
    
    USAGE:
        @router.get("/qrs/{kitsa_id}")
        @with_redirect_cache(key="qr_redirect", invalidation_keys=["kitsa_id"])
        async def redirect_qr(kitsa_id: str, db: DBSession):
            # Handler should return RedirectResponse
            return RedirectResponse(url=f"/profile/{profile_id}", status_code=301)
    
    Args:
        key: Cache key identifier (e.g., "qr_redirect")
        invalidation_keys: List of parameter names for cache invalidation
        ttl: Time to live in seconds (default: 24 hours = 86400s)
        enabled: Whether caching is enabled (default: True)
    
    Notes:
        - Only caches successful redirects (3xx status codes)
        - Reconstructs RedirectResponse from cached URL and status code
        - Uses same cache key generation logic as @with_cache
    """
    from fastapi.responses import RedirectResponse
    
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Get Redis client
            try:
                redis = await get_redis_client()
            except Exception as e:
                logger.warning(f"Failed to get Redis client: {e}. Caching disabled for this request.")
                redis = None
            
            # If caching is disabled or no redis available, just call the handler
            if not enabled or not redis:
                return await func(*args, **kwargs)
            
            # Generate cache key
            cache_key = _generate_cache_key(key, invalidation_keys, **kwargs)
            
            # Try to get from cache
            try:
                cached_data = await redis.get(cache_key)
                if cached_data:
                    if isinstance(cached_data, bytes):
                        cached_data = cached_data.decode('utf-8')
                    
                    redirect_info = json.loads(cached_data)
                    logger.info(f"Cache HIT: {cache_key}")
                    
                    # Reconstruct RedirectResponse from cached data
                    return RedirectResponse(
                        url=redirect_info['url'],
                        status_code=redirect_info.get('status_code', 301)
                    )
                else:
                    logger.info(f"Cache MISS: {cache_key}")
            except Exception as e:
                logger.warning(f"Redis get error for {cache_key}: {e}")
            
            # Execute the handler
            result = await func(*args, **kwargs)
            
            # Validate it's a RedirectResponse
            if not isinstance(result, RedirectResponse):
                logger.warning(
                    f"CACHE WARNING in '{func.__name__}': Handler must return RedirectResponse. "
                    f"Got {type(result).__name__}. Caching is DISABLED for this route."
                )
                return result
            
            # Only cache successful redirects (3xx status codes)
            if 300 <= result.status_code < 400:
                # Extract redirect information
                redirect_info = {
                    'url': str(result.headers.get('location', '')),
                    'status_code': result.status_code
                }
                
                # Cache in background (non-blocking)
                async def cache_redirect():
                    try:
                        serialized = json.dumps(redirect_info)
                        await redis.setex(cache_key, ttl, serialized.encode('utf-8'))
                        logger.info(f"Cached redirect for {cache_key} (TTL: {ttl}s)")
                    except Exception as e:
                        logger.warning(f"Redis set error for {cache_key}: {e}")
                
                asyncio.create_task(cache_redirect())
            
            return result
        
        return wrapper
    return decorator



